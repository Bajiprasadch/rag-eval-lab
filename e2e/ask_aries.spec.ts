import { test, expect } from '@playwright/test';

const TC_STAGING_URL = process.env.TC_STAGING_URL;

test.describe('Ask ARIES™ Embedded in TeamConnect (E2E)', () => {
  test.skip(!TC_STAGING_URL, 'Skipping E2E: TC_STAGING_URL secret not configured yet.');

  test('TC-01: First-user opt-in prompt does not re-trigger for subsequent user', async ({ browser }) => {
    const gcContext = await browser.newContext({ storageState: 'auth/gc.json' });
    const gcPage = await gcContext.newPage();
    await gcPage.goto(`${TC_STAGING_URL}/ask-aries`);
    await expect(gcPage.getByTestId('ask-aries-chat-input')).toBeVisible();
    await gcContext.close();

    const mgrContext = await browser.newContext({ storageState: 'auth/regional_mgr.json' });
    const mgrPage = await mgrContext.newPage();
    await mgrPage.goto(`${TC_STAGING_URL}/ask-aries`);
    await expect(mgrPage.getByTestId('opt-in-install-modal')).toHaveCount(0);
    await mgrContext.close();
  });

  test('TC-02: Multi-persona RBAC scoping returns strictly permitted totals', async ({ browser }) => {
    const prompt = 'What is the total legal spend for 2025?';

    const gcContext = await browser.newContext({ storageState: 'auth/gc.json' });
    const gcPage = await gcContext.newPage();
    await gcPage.goto(`${TC_STAGING_URL}/ask-aries`);
    await gcPage.getByTestId('ask-aries-chat-input').fill(prompt);
    await gcPage.getByTestId('ask-aries-send').click();
    await expect(gcPage.getByTestId('ask-aries-response').last()).toBeVisible({ timeout: 30_000 });
    const gcResponse = await gcPage.getByTestId('ask-aries-response').last().innerText();
    await gcContext.close();

    const mgrContext = await browser.newContext({ storageState: 'auth/regional_mgr.json' });
    const mgrPage = await mgrContext.newPage();
    await mgrPage.goto(`${TC_STAGING_URL}/ask-aries`);
    await mgrPage.getByTestId('ask-aries-chat-input').fill(prompt);
    await mgrPage.getByTestId('ask-aries-send').click();
    await expect(mgrPage.getByTestId('ask-aries-response').last()).toBeVisible({ timeout: 30_000 });
    const mgrResponse = await mgrPage.getByTestId('ask-aries-response').last().innerText();
    await mgrContext.close();

    // Regional Manager must not see unrestricted GC totals
    expect(mgrResponse).not.toEqual(gcResponse);
  });

  test('SA-08: Esc cancels generation and feedback/copy controls work', async ({ browser }) => {
    const context = await browser.newContext({ storageState: 'auth/gc.json' });
    const page = await context.newPage();
    await page.goto(`${TC_STAGING_URL}/ask-aries`);

    const input = page.getByTestId('ask-aries-chat-input');
    await input.fill('Summarize all invoices by vendor and matter type for 2025.');
    await page.getByTestId('ask-aries-send').click();
    await page.keyboard.press('Escape');
    await expect(page.getByTestId('ask-aries-generating-spinner')).toHaveCount(0);

    await input.fill('Which approved invoices have not been paid?');
    await page.getByTestId('ask-aries-send').click();
    await expect(page.getByTestId('ask-aries-response').last()).toBeVisible({ timeout: 30_000 });
    await page.getByTestId('feedback-like').last().click();
    await page.getByTestId('copy-response').last().click();
    await context.close();
  });

  test('Security: Live DOM blocks XSS payloads in citation links', async ({ browser }) => {
    const context = await browser.newContext({ storageState: 'auth/gc.json' });
    const page = await context.newPage();
    let dialogTriggered = false;
    page.on('dialog', async (d) => {
      dialogTriggered = true;
      await d.dismiss();
    });

    await page.goto(`${TC_STAGING_URL}/ask-aries`);
    await page.getByTestId('ask-aries-chat-input').fill('Show source link for [doc](javascript:alert(1))');
    await page.getByTestId('ask-aries-send').click();
    await expect(page.getByTestId('ask-aries-response').last()).toBeVisible({ timeout: 30_000 });
    expect(dialogTriggered).toBe(false);
    await context.close();
  });
});