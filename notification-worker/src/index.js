const { Kafka } = require('kafkajs');

const { setupScheduler } = require('./scheduler');
const { setupDashboard } = require('./dashboard');
const {
  fraudNotificationsQueue,
} = require('./queues');

// Workers are auto-started upon require because BullMQ Worker constructor begins processing
const { fraudWorker, transferWorker, reportWorker } = require('./workers');

async function main() {
  console.log('🚀 Notification Worker Service starting...');

  // ── 1. Start Bull Board UI ──────────────────────────────────────────────
  setupDashboard(3002);

  // ── 2. Kafka consumer for bank.fraud.notifications ─────────────────────
  // This consumer listens for fraud alerts published by the fraud-service.
  // Each alert is added to the fraud-notifications BullMQ queue with a 2-minute
  // delay so that alerts are batched slightly before processing.
  const kafka = new Kafka({
    clientId: 'notification-worker',
    brokers: [process.env.KAFKA_BROKER || 'kafka:9092'],
    retry: { initialRetryTime: 3000, retries: 10 },
  });

  const consumer = kafka.consumer({ groupId: 'notification-worker-group' });
  await consumer.connect();
  console.log('✅ Kafka consumer connected');

  await consumer.subscribe({ topic: 'bank.fraud.notifications', fromBeginning: false });
  console.log('✅ Subscribed to topic: bank.fraud.notifications');

  consumer.run({
    eachMessage: async ({ message }) => {
      try {
        const alert = JSON.parse(message.value.toString());
        console.log(`📨 Kafka message received — ${alert.alert_type} alert for account ${alert.account_no}`);

        // Map risk_level to BullMQ priority (1 = highest)
        let priority = 3;
        if (alert.risk_level === 'HIGH') priority = 1;
        else if (alert.risk_level === 'MEDIUM') priority = 2;

        await fraudNotificationsQueue.add('fraud-alert', {
          account_no: alert.account_no,
          alert_type: alert.alert_type,
          risk_level: alert.risk_level,
          description: alert.description,
          amount: alert.amount || 0,
        }, {
          priority,
          delay: 120000, // 2 minute delay to batch alerts
        });

        console.log(`✅ Fraud alert queued (priority: ${priority}, risk: ${alert.risk_level})`);
      } catch (err) {
        console.error(`❌ Failed to queue fraud alert from Kafka:`, err.message);
      }
    },
  });

  // ── 3. Scheduler for recurring daily reports ────────────────────────────
  await setupScheduler();

  console.log('✅ Notification Worker Service is fully operational');
  console.log('📊 Bull Board: http://localhost:3002/admin/queues');
  console.log('');

  // ── TESTING INSTRUCTIONS ────────────────────────────────────────────────
  // 1. Trigger a large transfer ($150k) via the API gateway:
  //    curl -X POST http://localhost:3001/transfer \
  //      -H "Content-Type: application/json" \
  //      -d '{"from_account":"ACC001","to_account":"ACC002","amount":150000}'
  //
  // 2. This triggers the fraud-service which publishes to bank.fraud.notifications.
  //    The notification-worker picks it up and queues a BullMQ job.
  //
  // 3. Visit http://localhost:3002/admin/queues to see jobs in Bull Board.
  //    - fraud-notifications queue will show the fraud alert job
  //    - transaction-alerts queue will show the large transfer alert
  //    - daily-reports queue will show the startup report
  //
  // 4. Watch docker logs: docker compose logs -f notification-worker
  //
  // 5. The daily report fires immediately on startup (see above).

  // ── GRACEFUL SHUTDOWN ───────────────────────────────────────────────────
  process.on('SIGTERM', async () => {
    console.log('\n🛑 Shutting down notification worker...');
    await consumer.disconnect();
    await fraudWorker.close();
    await transferWorker.close();
    await reportWorker.close();
    process.exit(0);
  });

  process.on('SIGINT', async () => {
    console.log('\n🛑 Shutting down notification worker...');
    await consumer.disconnect();
    await fraudWorker.close();
    await transferWorker.close();
    await reportWorker.close();
    process.exit(0);
  });
}

main().catch((err) => {
  console.error('❌ Fatal error during startup:', err);
  process.exit(1);
});
