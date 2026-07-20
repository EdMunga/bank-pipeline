const express = require('express');
const { createBullBoard } = require('@bull-board/api');
const { BullMQAdapter } = require('@bull-board/api/bullMQAdapter');
const { ExpressAdapter } = require('@bull-board/express');

const {
  fraudNotificationsQueue,
  transactionAlertsQueue,
  dailyReportsQueue,
} = require('./queues');

function setupDashboard(port) {
  const serverAdapter = new ExpressAdapter();
  serverAdapter.setBasePath('/admin/queues');

  createBullBoard({
    queues: [
      new BullMQAdapter(fraudNotificationsQueue),
      new BullMQAdapter(transactionAlertsQueue),
      new BullMQAdapter(dailyReportsQueue),
    ],
    serverAdapter,
  });

  const app = express();
  app.use('/admin/queues', serverAdapter.getRouter());

  app.listen(port, () => {
    console.log(`📊 Bull Board dashboard: http://localhost:${port}/admin/queues`);
  });
}

module.exports = { setupDashboard };
