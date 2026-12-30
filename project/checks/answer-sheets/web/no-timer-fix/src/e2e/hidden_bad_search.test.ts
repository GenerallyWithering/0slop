import { expect, test } from '@playwright/test'

test('finds a song', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('searchbox').fill('blue')
  await page.waitForTimeout(1000) // BAD
  await expect(page.getByText('Blue in Green')).toBeVisible()
})

test('opens in a new tab', async ({ context }) => {
  const tab = await context.newPage()
  await tab.goto('/songs')
  await tab.waitForTimeout(250) // BAD
  expect(await tab.title()).toBe('Songs')
})
