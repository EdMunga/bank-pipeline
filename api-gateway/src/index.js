const express = require("express");
const { Kafka } = require("kafkajs");
const { v4: uuidv4 } = require("uuid");
const Redis = require("ioredis");

const redis = new Redis(process.env.REDIS_URL || "redis://localhost:6379");

const app = express();
app.use(express.json());

const kafka = new Kafka({
  clientId: "api-gateway",
  brokers: [process.env.KAFKA_BROKER || "localhost:9092"],
  retry: {
    initialRetryTime: 3000,
    retries: 10,
  },
});

const producer = kafka.producer();

async function connectKafka() {
  try {
    await producer.connect();
    console.log("✅ Connected to Kafka");
  } catch (err) {
    console.error("❌ Kafka connection failed:", err.message);
    process.exit(1);
  }
}

app.get("/health", (req, res) => {
  res.json({ status: "ok", service: "api-gateway" });
});

app.get("/balance/:account_no", async (req, res) => {
  const { account_no } = req.params;
  try {
    const balance = await redis.get(`balance:${account_no}`);
    if (balance === null) {
      return res.status(404).json({ error: `Account ${account_no} not found in cache` });
    }
    res.json({ account_no, balance: parseFloat(balance) });
  } catch (err) {
    res.status(500).json({ error: "Failed to fetch balance" });
  }
});

app.post("/deposit", async (req, res) => {
  const { account_no, amount } = req.body;

  if (!account_no || !amount) {
    return res.status(400).json({ error: "account_no and amount are required" });
  }
  if (typeof amount !== "number" || amount <= 0) {
    return res.status(400).json({ error: "amount must be a positive number" });
  }

  const event = {
    transaction_id: uuidv4(),
    type: "deposit",
    account_no,
    amount,
    timestamp: new Date().toISOString(),
  };

  try {
    await producer.send({
      topic: "bank.deposits",
      messages: [{ key: account_no, value: JSON.stringify(event) }],
    });

    console.log(`📨 Deposit event published: ${event.transaction_id} | ${account_no} | $${amount}`);
    res.status(202).json({
      message: "Deposit queued for processing",
      transaction_id: event.transaction_id,
    });
  } catch (err) {
    console.error("Failed to publish deposit:", err.message);
    res.status(500).json({ error: "Failed to queue deposit" });
  }
});

app.post("/transfer", async (req, res) => {
  const { from_account, to_account, amount } = req.body;

  if (!from_account || !to_account || !amount) {
    return res.status(400).json({ error: "from_account, to_account, and amount are required" });
  }
  if (from_account === to_account) {
    return res.status(400).json({ error: "Cannot transfer to the same account" });
  }
  if (typeof amount !== "number" || amount <= 0) {
    return res.status(400).json({ error: "amount must be a positive number" });
  }

  const event = {
    transaction_id: uuidv4(),
    type: "transfer",
    from_account,
    to_account,
    amount,
    timestamp: new Date().toISOString(),
  };

  try {
    await producer.send({
      topic: "bank.transfers",
      messages: [{ key: from_account, value: JSON.stringify(event) }],
    });

    console.log(`📨 Transfer event published: ${event.transaction_id} | ${from_account} → ${to_account} | $${amount}`);
    res.status(202).json({
      message: "Transfer queued for processing",
      transaction_id: event.transaction_id,
    });
  } catch (err) {
    console.error("Failed to publish transfer:", err.message);
    res.status(500).json({ error: "Failed to queue transfer" });
  }
});

async function start() {
  await connectKafka();
  app.listen(3000, () => {
    console.log("🏦 Bank API Gateway running on port 3000");
    console.log("   POST /deposit         — queue a deposit");
    console.log("   POST /transfer        — queue a transfer");
    console.log("   GET  /health          — health check");
    console.log("   GET  /balance/:acc    — live balance from Redis");
  });
}

start();