const { defineConfig } = require('@playwright/test');
module.exports = defineConfig({
  testDir: './specs',
  timeout: 90000,
  retries: 1,
  workers: 1,
  use: {
    baseURL: process.env.BASE_URL || 'http://localhost:8091',
    locale: 'pt-BR',
    viewport: { width: 1440, height: 960 },
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  reporter: [['list'], ['html', { outputFolder: 'playwright-report', open: 'never' }]],
});
