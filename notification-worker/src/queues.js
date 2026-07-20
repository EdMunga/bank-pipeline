const { Queue } = require('bullmq');

const connection = { host: 'redis', port: 6379 };

const fraudNotificationsQueue = new Queue('fraud-notifications', {
  connection,
  defaultJobOptions: {
    attempts: 3,
    backoff: { type: 'exponential', delay: 2000 },
  },
});

const transactionAlertsQueue = new Queue('transaction-alerts', {
  connection,
  defaultJobOptions: {
    attempts: 2,
  },
});

const dailyReportsQueue = new Queue('daily-reports', {
  connection,
  defaultJobOptions: {
    attempts: 2,
  },
});

module.exports = {
  fraudNotificationsQueue,
  transactionAlertsQueue,
  dailyReportsQueue,
  connection,
};
