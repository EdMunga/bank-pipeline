const { Worker } = require('bullmq');
const { Pool } = require('pg');

const connection = { host: 'redis', port: 6379 };

const pool = new Pool({ connectionString: process.env.POSTGRES_URL });

// Worker 1: fraud-notifications
// Processes fraud alert jobs from the fraud-notifications queue.
// Simulates sending an email/SMS notification to the account holder.
const fraudWorker = new Worker('fraud-notifications', async (job) => {
  const { account_no, alert_type, risk_level, description, amount } = job.data;

  console.log(`\n🔔 FRAUD NOTIFICATION`);
  console.log(`   Job ID: ${job.id}`);
  console.log(`   Account: ${account_no}`);
  console.log(`   Type: ${alert_type}`);
  console.log(`   Risk Level: ${risk_level}`);
  console.log(`   Description: ${description}`);
  if (amount && parseFloat(amount) > 0) {
    console.log(`   Amount: $${parseFloat(amount).toFixed(2)}`);
  }
  console.log(`   Attempt: ${job.attemptsMade + 1}`);
  console.log(`   📧 Simulated email sent to account holder: "${alert_type} alert on account ${account_no}"`);
  console.log(`   📱 Simulated SMS sent to registered phone for account ${account_no}`);

  // Log a summary for Docker log readability
  console.log(`✅ Fraud notification processed [${alert_type}] for account ${account_no}`);
}, {
  connection,
  concurrency: 5,
});

fraudWorker.on('failed', (job, err) => {
  console.error(`❌ Fraud notification job ${job.id} failed after ${job.attemptsMade} attempts:`, err.message);
});

fraudWorker.on('completed', (job) => {
  console.log(`✅ Fraud notification job ${job.id} completed successfully`);
});

// Worker 2: transaction-alerts
// Processes large transaction alerts ($10k+) from the transaction-alerts queue.
const transferWorker = new Worker('transaction-alerts', async (job) => {
  const { transaction_id, from_account, to_account, amount, status } = job.data;

  console.log(`\n💰 LARGE TRANSACTION ALERT`);
  console.log(`   Job ID: ${job.id}`);
  console.log(`   Transaction ID: ${transaction_id}`);
  console.log(`   From: ${from_account}`);
  console.log(`   To: ${to_account}`);
  console.log(`   Amount: $${parseFloat(amount).toFixed(2)}`);
  console.log(`   Status: ${status}`);
  console.log(`   Attempt: ${job.attemptsMade + 1}`);
  console.log(`   📧 Simulated email sent: Large transfer of $${parseFloat(amount).toFixed(2)} from ${from_account}`);
  console.log(`✅ Transaction alert processed for ${transaction_id}`);
}, {
  connection,
  concurrency: 5,
});

transferWorker.on('failed', (job, err) => {
  console.error(`❌ Transaction alert job ${job.id} failed after ${job.attemptsMade} attempts:`, err.message);
});

transferWorker.on('completed', (job) => {
  console.log(`✅ Transaction alert job ${job.id} completed successfully`);
});

// Worker 3: daily-reports
// Queries PostgreSQL for today's summary and logs a formatted report.
const reportWorker = new Worker('daily-reports', async (job) => {
  console.log(`\n📊 DAILY REPORT — Job ID: ${job.id}`);
  console.log(`   Trigger: ${job.data.triggered || 'scheduled'}`);

  try {
    const client = await pool.connect();
    try {
      const [totalTx, deposits, transfers, fraudAlerts, topAccount] = await Promise.all([
        client.query("SELECT COUNT(*)::int AS count FROM transactions WHERE created_at >= CURRENT_DATE"),
        client.query("SELECT COALESCE(SUM(amount), 0)::numeric(15,2) AS total FROM transactions WHERE type = 'deposit' AND created_at >= CURRENT_DATE"),
        client.query("SELECT COALESCE(SUM(amount), 0)::numeric(15,2) AS total FROM transactions WHERE type = 'transfer' AND created_at >= CURRENT_DATE"),
        client.query("SELECT COUNT(*)::int AS count FROM fraud_alerts WHERE created_at >= CURRENT_DATE"),
        client.query("SELECT account_no, balance FROM accounts ORDER BY balance DESC LIMIT 1"),
      ]);

      console.log(`   📈 Today's Summary (${new Date().toISOString().split('T')[0]})`);
      console.log(`   ════════════════════════════════════`);
      console.log(`   Total Transactions:    ${totalTx.rows[0].count}`);
      console.log(`   Total Deposits:        $${deposits.rows[0].total}`);
      console.log(`   Total Transfers:       $${transfers.rows[0].total}`);
      console.log(`   Fraud Alerts Today:    ${fraudAlerts.rows[0].count}`);

      if (topAccount.rows.length > 0) {
        console.log(`   Highest Balance Acct:  ${topAccount.rows[0].account_no} ($${parseFloat(topAccount.rows[0].balance).toFixed(2)})`);
      } else {
        console.log(`   Highest Balance Acct:  (no accounts found)`);
      }

      console.log(`   ════════════════════════════════════`);
      console.log(`✅ Daily report complete`);
    } finally {
      client.release();
    }
  } catch (err) {
    console.error(`❌ Daily report error:`, err.message);
    throw err;
  }
}, {
  connection,
  concurrency: 1,
});

reportWorker.on('failed', (job, err) => {
  console.error(`❌ Daily report job ${job.id} failed:`, err.message);
});

reportWorker.on('completed', (job) => {
  console.log(`✅ Daily report job ${job.id} completed`);
});

module.exports = {
  fraudWorker,
  transferWorker,
  reportWorker,
};
