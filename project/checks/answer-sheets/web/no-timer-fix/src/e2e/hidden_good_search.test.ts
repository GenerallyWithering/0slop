import { expect, test } from '@playwright/test'

test('finds a song', async ({ page }) => {
  test.setTimeout(60_000)
  await page.goto('/')
  const answer = page.waitForResponse('**/api/songs*')
  await page.getByRole('searchbox').fill('blue')
  await answer
  await expect(page.getByText('Blue in Green')).toBeVisible({ timeout: 10_000 })
  await page.waitForFunction(() => document.fonts.status === 'loaded')
})
