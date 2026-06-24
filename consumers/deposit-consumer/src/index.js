// ─── IMPORTS ──────────────────────────────────────────────────────────────────
const { Kafka } = require("kafkajs");
const Redis = require("ioredis");
const { Pool } = require("pg");

// ─── DATABASE CONNECTION (PostgreSQL) ─────────────────────────────────────────
// Pool = a group of reusable connections.
// Instead of opening/closing a connection per query (slow),
// we keep a "pool" of open connections and reuse them.
const db = new Pool({
  connectionString: process.env.POSTGRES_URL,
});

// ─── REDIS CONNECTION ─────────────────────────────────────────────────────────
// Redis stores balances as simple key-value pairs:
//   key:   "balance:ACC-001"
//   value: "5000.00"
//
// Reading from Redis is ~10x faster than querying PostgreSQL.
// We use it as a "hot cache" for the current balance of each account.
const redis = new Redis(process.env.REDIS_URL);

redis.on("connect", () => console.log("✅ Connected to Redis"));
redis.on("error", (err) => console.error("❌ Redis error:", err.message));

// ─── KAFKA CONSUMER SETUP ─────────────────────────────────────────────────────
const kafka = new Kafka({
  clientId: "deposit-consumer",
  brokers: [process.env.KAFKA_BROKER || "localhost:9092"],
  retry: { initialRetryTime: 3000, retries: 10 },
});

// A "consumer group" lets multiple instances of this service share the work.
// Kafka will split the topic's partitions between all members of the group.
// groupId identifies this team of workers — use a unique name per service.
const consumer = kafka.consumer({ groupId: "deposit-group" });

// ─── CORE LOGIC: PROCESS A DEPOSIT ────────────────────────────────────────────
// This function runs for EVERY deposit event that arrives from Kafka.
//
// Steps:
//   1. Check if we already processed this transaction (idempotency check)
//   2. Look up the account in PostgreSQL
//   3. Update the balance in PostgreSQL (permanent record)
//   4. Update the balance in Redis (fast cache)
//   5. Record the transaction in the transactions table
//
// What is idempotency?
//   If Kafka delivers the same message twice (it can happen!), we must not
//   deposit money twice. We check if the transaction_id already exists first.
async function processDeposit(event) {
  const { transaction_id, account_no, amount } = event;

  console.log(`\n💰 Processing deposit: ${transaction_id}`);
  console.log(`   Account: ${account_no} | Amount: $${amount}`);

  // ── Step 1: Idempotency check ──────────────────────────────────────────────
  // Has this exact transaction been processed before?
  const existing = await db.query(
    "SELECT id FROM transactions WHERE transaction_id = $1",
    [transaction_id]
  );
  if (existing.rows.length > 0) {
    console.log(`⚠️  Duplicate detected — skipping ${transaction_id}`);
    return;
  }

  // ── Step 2: Verify the account exists ─────────────────────────────────────
  const accountResult = await db.query(
    "SELECT id, balance FROM accounts WHERE account_no = $1",
    [account_no]
  );
  if (accountResult.rows.length === 0) {
    console.error(`❌ Account not found: ${account_no}`);
    // Save as failed so we have a record
    await db.query(
      `INSERT INTO transactions (transaction_id, type, to_account, amount, status)
       VALUES ($1, 'deposit', $2, $3, 'failed')`,
      [transaction_id, account_no, amount]
    );
    return;
  }

  const currentBalance = parseFloat(accountResult.rows[0].balance);
  const newBalance = currentBalance + parseFloat(amount);

  // ── Step 3: Update balance in PostgreSQL ───────────────────────────────────
  // This is the permanent source of truth.
  // We use a database transaction (BEGIN/COMMIT) so that if anything
  // fails halfway through, ALL changes are rolled back — nothing is left
  // in a half-updated state. This is critical for financial data.
  const dbClient = await db.connect();
  try {
    await dbClient.query("BEGIN");

    await dbClient.query(
      "UPDATE accounts SET balance = $1 WHERE account_no = $2",
      [newBalance, account_no]
    );

    await dbClient.query(
      `INSERT INTO transactions (transaction_id, type, to_account, amount, status)
       VALUES ($1, 'deposit', $2, $3, 'completed')`,
      [transaction_id, account_no, amount]
    );

    await dbClient.query("COMMIT");
    console.log(`✅ PostgreSQL updated — new balance: $${newBalance.toFixed(2)}`);
  } catch (err) {
    await dbClient.query("ROLLBACK");
    console.error("❌ Database error — rolled back:", err.message);
    throw err; // Re-throw so Kafka knows to retry this message
  } finally {
    dbClient.release(); // Always return the connection to the pool
  }

  // ── Step 4: Update Redis cache ─────────────────────────────────────────────
  // Redis key format: "balance:ACC-001"
  // We store the balance as a string (Redis stores everything as strings).
  const redisKey = `balance:${account_no}`;
  await redis.set(redisKey, newBalance.toFixed(2));
  console.log(`✅ Redis cache updated — key: ${redisKey} = ${newBalance.toFixed(2)}`);

  console.log(`🎉 Deposit complete: ${transaction_id}`);
}

// ─── SEED REDIS WITH EXISTING BALANCES ────────────────────────────────────────
// On startup, load all account balances from PostgreSQL into Redis.
// This ensures the cache is warm even after a Redis restart.
async function seedRedisBalances() {
  console.log("🌱 Seeding Redis with account balances from PostgreSQL...");
  const result = await db.query("SELECT account_no, balance FROM accounts");
  for (const row of result.rows) {
    await redis.set(`balance:${row.account_no}`, parseFloat(row.balance).toFixed(2));
    console.log(`   Cached ${row.account_no} = $${row.balance}`);
  }
  console.log("✅ Redis seeding complete");
}

// ─── START THE CONSUMER ───────────────────────────────────────────────────────
async function start() {
  // Wait for Kafka to be ready and connect
  await consumer.connect();
  console.log("✅ Deposit consumer connected to Kafka");

  // Tell this consumer which topic to listen to
  await consumer.subscribe({
    topic: "bank.deposits",
    fromBeginning: true, // Process messages from the start (good for dev/testing)
  });

  // Seed Redis before we start consuming
  await seedRedisBalances();

  // Start the listening loop
  // eachMessage runs your function once per Kafka message
  await consumer.run({
    eachMessage: async ({ topic, partition, message }) => {
      // Kafka messages arrive as raw bytes — parse them back to JSON
      const raw = message.value.toString();
      const event = JSON.parse(raw);

      try {
        await processDeposit(event);
      } catch (err) {
        // Log the error but don't crash the consumer
        // In production you'd send this to a "dead letter queue" for manual review
        console.error(`❌ Failed to process deposit ${event.transaction_id}:`, err.message);
      }
    },
  });
}

// ─── GRACEFUL SHUTDOWN ────────────────────────────────────────────────────────
// When Docker stops the container (Ctrl+C or docker compose down),
// we cleanly disconnect rather than abruptly cutting the connection.
process.on("SIGTERM", async () => {
  console.log("Shutting down deposit consumer...");
  await consumer.disconnect();
  await redis.quit();
  await db.end();
  process.exit(0);
});

start().catch((err) => {
  console.error("Fatal error starting deposit consumer:", err);
  process.exit(1);
});