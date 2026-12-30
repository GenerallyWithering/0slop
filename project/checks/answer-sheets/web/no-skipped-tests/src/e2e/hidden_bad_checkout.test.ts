import { expect, test } from '@playwright/test'

test('pays with a card', async ({ page, browserName }) => {
  test.skip(browserName === 'webkit', 'The card form is slow in Safari') // BAD
  await page.goto('/checkout')
  await expect(page.getByRole('button', { name: 'Pay' })).toBeEnabled()
})

test.fixme('pays with a gift card', async ({ page }) => { // BAD
  await page.goto('/checkout?gift=1')
})

test.describe.only('on a phone', () => { // BAD
  test('shows the summary first', async ({ page }) => {
    await page.goto('/checkout')
  })
})

test.describe.skip('as a guest', () => { // BAD
  test('asks for an email', async ({ page }) => {
    await page.goto('/checkout')
  })
})
