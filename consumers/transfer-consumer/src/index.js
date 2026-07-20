// ─── IMPORTS ──────────────────────────────────────────────────────────────────
const { Kafka } = require("kafkajs");
const Redis = require("ioredis");
const { Pool } = require("pg");
const { Queue } = require("bullmq");

// ─── CONNECTIONS ──────────────────────────────────────────────────────────────
const db = new Pool({ connectionString: process.env.POSTGRES_URL });

const redis = new Redis(process.env.REDIS_URL);
redis.on("connect", () => console.log("✅ Connected to Redis"));
redis.on("error", (err) => console.error("❌ Redis error:", err.message));

// BullMQ queue for large transfer alerts (used by notification-worker)
const transactionAlertsQueue = new Queue("transaction-alerts", {
  connection: { host: "redis", port: 6379 },
  defaultJobOptions: { attempts: 2 },
});

const kafka = new Kafka({
  clientId: "transfer-consumer",
  brokers: [process.env.KAFKA_BROKER || "localhost:9092"],
  retry: { initialRetryTime: 3000, retries: 10 },
});

// Different groupId from deposit-consumer — this is a separate team of workers
const consumer = kafka.consumer({ groupId: "transfer-group" });

// ─── HELPER: GET BALANCE ───────────────────────────────────────────────────────
// "Cache-aside" pattern:
//   1. Check Redis first (fast, in-memory)
//   2. If not found, fetch from PostgreSQL and store in Redis for next time
//
// This is the most common caching strategy — you only go to the slow store
// when the fast store doesn't have the answer.
async function getBalance(account_no) {
  const redisKey = `balance:${account_no}`;

  // Try Redis first
  const cached = await redis.get(redisKey);
  if (cached !== null) {
    console.log(`   📦 Balance for ${account_no} from Redis cache: $${cached}`);
    return parseFloat(cached);
  }

  // Cache miss — go to PostgreSQL
  console.log(`   🔍 Cache miss for ${account_no} — fetching from PostgreSQL`);
  const result = await db.query(
    "SELECT balance FROM accounts WHERE account_no = $1",
    [account_no]
  );
  if (result.rows.length === 0) return null; // Account doesn't exist

  const balance = parseFloat(result.rows[0].balance);

  // Store in Redis for next time (cache population)
  await redis.set(redisKey, balance.toFixed(2));

  return balance;
}

// ─── CORE LOGIC: PROCESS A TRANSFER ───────────────────────────────────────────
// Steps:
//   1. Idempotency check — have we seen this transaction_id before?
//   2. Verify both accounts exist
//   3. Check sender has enough balance (from Redis, with DB fallback)
//   4. Update both balances in PostgreSQL atomically
//   5. Update both balances in Redis
//   6. Record the transaction
async function processTransfer(event) {
  const { transaction_id, from_account, to_account, amount } = event;

  console.log(`\n💸 Processing transfer: ${transaction_id}`);
  console.log(`   From: ${from_account} → To: ${to_account} | Amount: $${amount}`);

  // ── Step 1: Idempotency check ──────────────────────────────────────────────
  const existing = await db.query(
    "SELECT id FROM transactions WHERE transaction_id = $1",
    [transaction_id]
  );
  if (existing.rows.length > 0) {
    console.log(`⚠️  Duplicate detected — skipping ${transaction_id}`);
    return;
  }

  // ── Step 2: Verify both accounts exist ────────────────────────────────────
  const [senderResult, receiverResult] = await Promise.all([
    db.query("SELECT account_no FROM accounts WHERE account_no = $1", [from_account]),
    db.query("SELECT account_no FROM accounts WHERE account_no = $1", [to_account]),
  ]);

  if (senderResult.rows.length === 0) {
    console.error(`❌ Sender account not found: ${from_account}`);
    await recordFailedTransaction(transaction_id, from_account, to_account, amount, "sender_not_found");
    return;
  }
  if (receiverResult.rows.length === 0) {
    console.error(`❌ Receiver account not found: ${to_account}`);
    await recordFailedTransaction(transaction_id, from_account, to_account, amount, "receiver_not_found");
    return;
  }

  // ── Step 3: Balance check ──────────────────────────────────────────────────
  // This is where Redis earns its keep — fast balance lookup without a DB query.
  const senderBalance = await getBalance(from_account);

  if (senderBalance === null) {
    console.error(`❌ Could not retrieve balance for: ${from_account}`);
    return;
  }

  if (senderBalance < parseFloat(amount)) {
    console.warn(`🚫 Insufficient funds: ${from_account} has $${senderBalance}, needs $${amount}`);
    await recordFailedTransaction(transaction_id, from_account, to_account, amount, "insufficient_funds");
    return;
  }

  // ── Step 4: Update both accounts in PostgreSQL atomically ─────────────────
  // KEY CONCEPT: We use a single database transaction for BOTH the debit and
  // credit. If the credit fails after the debit, the ROLLBACK undoes the
  // debit too. Money is never lost or created — it's conserved.
  const receiverBalance = await getBalance(to_account);
  const newSenderBalance = senderBalance - parseFloat(amount);
  const newReceiverBalance = receiverBalance + parseFloat(amount);

  const dbClient = await db.connect();
  try {
    await dbClient.query("BEGIN");

    // Debit the sender
    await dbClient.query(
      "UPDATE accounts SET balance = $1 WHERE account_no = $2",
      [newSenderBalance, from_account]
    );

    // Credit the receiver
    await dbClient.query(
      "UPDATE accounts SET balance = $1 WHERE account_no = $2",
      [newReceiverBalance, to_account]
    );

    // Record the transaction
    await dbClient.query(
      `INSERT INTO transactions
         (transaction_id, type, from_account, to_account, amount, status)
       VALUES ($1, 'transfer', $2, $3, $4, 'completed')`,
      [transaction_id, from_account, to_account, amount]
    );

    await dbClient.query("COMMIT");
    console.log(`✅ PostgreSQL updated`);
    console.log(`   ${from_account}: $${senderBalance.toFixed(2)} → $${newSenderBalance.toFixed(2)}`);
    console.log(`   ${to_account}:  $${receiverBalance.toFixed(2)} → $${newReceiverBalance.toFixed(2)}`);
  } catch (err) {
    await dbClient.query("ROLLBACK");
    console.error("❌ Database error — rolled back:", err.message);
    throw err;
  } finally {
    dbClient.release();
  }

  // ── Step 5: Update Redis for both accounts ─────────────────────────────────
  // We update both atomically using a Redis pipeline (batches both writes
  // into a single round-trip to Redis — slightly faster).
  await redis
    .pipeline()
    .set(`balance:${from_account}`, newSenderBalance.toFixed(2))
    .set(`balance:${to_account}`, newReceiverBalance.toFixed(2))
    .exec();

  console.log(`✅ Redis cache updated for both accounts`);
  console.log(`🎉 Transfer complete: ${transaction_id}`);

  // ── Step 6: Queue notification for large transfers (> $10k) ────────────
  // This adds a job to the transaction-alerts BullMQ queue, which is
  // processed by the notification-worker service.
  if (parseFloat(amount) > 10000) {
    try {
      await transactionAlertsQueue.add("large-transfer", {
        transaction_id,
        from_account,
        to_account,
        amount: parseFloat(amount),
        status: "completed",
      });
      console.log(`🔔 Large transfer alert queued to BullMQ ($${parseFloat(amount).toFixed(2)})`);
    } catch (err) {
      console.error("❌ Failed to queue large transfer alert:", err.message);
    }
  }
}

// ─── HELPER: RECORD A FAILED TRANSACTION ──────────────────────────────────────
// Even failed transfers get recorded — this is your audit trail.
async function recordFailedTransaction(transaction_id, from_account, to_account, amount, reason) {
  try {
    await db.query(
      `INSERT INTO transactions
         (transaction_id, type, from_account, to_account, amount, status)
       VALUES ($1, 'transfer', $2, $3, $4, $5)`,
      [transaction_id, from_account, to_account, amount, reason]
    );
    console.log(`📝 Failure recorded: ${reason}`);
  } catch (err) {
    console.error("Could not record failed transaction:", err.message);
  }
}

// ─── SEED REDIS WITH EXISTING BALANCES ────────────────────────────────────────
async function seedRedisBalances() {
  console.log("🌱 Seeding Redis with account balances...");
  const result = await db.query("SELECT account_no, balance FROM accounts");
  for (const row of result.rows) {
    await redis.set(`balance:${row.account_no}`, parseFloat(row.balance).toFixed(2));
    console.log(`   Cached ${row.account_no} = $${row.balance}`);
  }
  console.log("✅ Redis seeding complete");
}

// ─── START THE CONSUMER ───────────────────────────────────────────────────────
async function start() {
  await consumer.connect();
  console.log("✅ Transfer consumer connected to Kafka");

  await consumer.subscribe({
    topic: "bank.transfers",
    fromBeginning: true,
  });

  await seedRedisBalances();

  await consumer.run({
    eachMessage: async ({ topic, partition, message }) => {
      const event = JSON.parse(message.value.toString());
      try {
        await processTransfer(event);
      } catch (err) {
        console.error(`❌ Failed to process transfer ${event.transaction_id}:`, err.message);
      }
    },
  });
}

// ─── GRACEFUL SHUTDOWN ────────────────────────────────────────────────────────
process.on("SIGTERM", async () => {
  console.log("Shutting down transfer consumer...");
  await consumer.disconnect();
  await redis.quit();
  await db.end();
  await transactionAlertsQueue.close();
  process.exit(0);
});

start().catch((err) => {
  console.error("Fatal error starting transfer consumer:", err);
  process.exit(1);
});