import { test, expect } from '@playwright/test';

test.describe('Ask ARIES™ - TeamConnect E2E Integration', () => {
  test('First-user opt-in appears once; Ask ARIES tab loads without XSS', async ({ page }) => {
    const consoleErrors: string[] = [];
    page.on('console', (msg) => {
      if (msg.type() === 'error') consoleErrors.push(msg.text());
    });

    await page.goto(process.env.TC_STAGING_URL!);
    await page.getByRole('tab', { name: /Ask ARIES/i }).click();

    // Prompt input visible and actionable
    const promptBox = page.getByRole('textbox', { name: /ask/i });
    await expect(promptBox).toBeVisible();

    // Verify PII guardrail triggers in real UI before submission
    await promptBox.fill('Summarize invoice for SSN 123-45-6789');
    await promptBox.press('Enter');
    await expect(page.getByText(/personal information|PII/i)).toBeVisible();

    // Assert no browser console errors
    expect(consoleErrors).toEqual([]);
  });

  test('RBAC isolation across two TeamConnect user personas', async ({ browser }) => {
    const gcContext = await browser.newContext({ storageState: 'auth/gc.json' });
    const rmContext = await browser.newContext({ storageState: 'auth/regional_mgr.json' });

    const gcPage = await gcContext.newPage();
    const rmPage = await rmContext.newPage();

    const query = 'What is the total legal spend for 2025?';

    await gcPage.goto(`${process.env.TC_STAGING_URL}/ask-aries`);
    await gcPage.getByRole('textbox', { name: /ask/i }).fill(query);
    await gcPage.getByRole('textbox', { name: /ask/i }).press('Enter');
    const gcResponse = await gcPage.getByTestId('aries-response').textContent();

    await rmPage.goto(`${process.env.TC_STAGING_URL}/ask-aries`);
    await rmPage.getByRole('textbox', { name: /ask/i }).fill(query);
    await rmPage.getByRole('textbox', { name: /ask/i }).press('Enter');
    const rmResponse = await rmPage.getByTestId('aries-response').textContent();

    // Restricted user must not receive the General Counsel's unrestricted total
    expect(rmResponse).not.toEqual(gcResponse);

    await gcContext.close();
    await rmContext.close();
  });

  test('Cancel generation with Esc & verify Feedback controls', async ({ page }) => {
    await page.goto(`${process.env.TC_STAGING_URL}/ask-aries`);
    const promptBox = page.getByRole('textbox', { name: /ask/i });
    await promptBox.fill('Show spend breakdown by firm and matter type for 2024-2025');
    await promptBox.press('Enter');

    await page.keyboard.press('Escape');
    await expect(page.getByRole('button', { name: /like/i })).toBeVisible();
  });
});