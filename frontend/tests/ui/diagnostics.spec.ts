import { test } from '@playwright/test';

test('diagnostics: capture console errors and failed requests', async ({ page }) => {
  const issues: string[] = [];
  page.on('console', (msg) => {
    if (msg.type() === 'error') issues.push(`console:${msg.text()}`);
  });
  page.on('pageerror', (err) => issues.push(`pageerror:${err.message}`));
  page.on('requestfailed', (req) => issues.push(`requestfailed:${req.url()}`));

  await page.goto('/', { waitUntil: 'networkidle' });
  if (issues.length) {
    // eslint-disable-next-line no-console
    console.log(JSON.stringify(issues, null, 2));
  }
});


