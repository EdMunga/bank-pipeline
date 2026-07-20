const { dailyReportsQueue } = require('./queues');

async function setupScheduler() {
  // Schedule a recurring job to run every day at midnight
  // Uses BullMQ's upsertJobScheduler for cron-based repeatable jobs
  await dailyReportsQueue.upsertJobScheduler('daily-report-midnight', {
    pattern: '0 0 * * *',
    data: { triggered: 'scheduled' },
    opts: {
      jobId: 'daily-report-midnight',
    },
  });
  console.log('⏰ Daily report scheduler registered (cron: 0 0 * * *)');

  // Add an immediate daily report job so we can see it work right away
  await dailyReportsQueue.add('daily-report-startup', { triggered: 'startup' });
  console.log('📊 Immediate daily report job added to queue');
}

module.exports = { setupScheduler };
