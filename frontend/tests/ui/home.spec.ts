import { test, expect } from '@playwright/test';

test.describe('Homepage', () => {
  test('loads and shows main sections', async ({ page }) => {
    await page.goto('/');

    await expect(page.getByRole('heading', { name: 'InsightAI' })).toBeVisible();
    await expect(page.getByText('AI-Powered Document Intelligence Platform')).toBeVisible();

    await expect(page.getByRole('heading', { name: 'Upload Documents' })).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Your Documents' })).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Search & Ask Questions' })).toBeVisible();
    await expect(page.getByRole('heading', { name: 'AI Agent Chat', exact: true })).toBeVisible();
  });
});


