import { render, screen } from '@testing-library/react'
import { describe, expect, it, test, xdescribe, xit } from 'vitest'
import { Cart } from './cart'

describe('Cart', () => {
  it.skip('shows the total', () => { // BAD
    render(<Cart items={[]} />)
    expect(screen.getByText('€0')).toBeVisible()
  })

  xit('removes an item', () => { // BAD
    render(<Cart items={['tea']} />)
  })

  test.todo('keeps the cart after a reload') // BAD

  it.only('renders', () => { // BAD
    render(<Cart items={['tea']} />)
    expect(screen.getByText('tea')).toBeVisible()
  })

  it.skipIf(process.env.CI)('works in Safari', () => { // BAD
    expect(navigator.userAgent).toContain('Safari')
  })

  it.skip.each([1, 2, 3])('counts %i items', (count) => { // BAD
    expect(count).toBeGreaterThan(0)
  })
})

describe.skip('discounts', () => { // BAD
  it('takes off 10%', () => {
    expect(0.9 * 100).toBe(90)
  })
})

xdescribe('shipping', () => { // BAD
  it('is free above 50', () => {
    expect(true).toBe(true)
  })
})

describe.only('coupons', () => { // BAD
  test.concurrent.skip('are checked on the server', async () => { // BAD
    expect(await fetch('/api/coupons')).toBeDefined()
  })
})
