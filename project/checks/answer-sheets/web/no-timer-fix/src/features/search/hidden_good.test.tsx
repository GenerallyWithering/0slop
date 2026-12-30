import { render, screen, waitFor } from '@testing-library/react'
import { expect, it, vi } from 'vitest'
import { debounce } from '@/lib/hidden_good_debounce'
import { TimeoutSettings } from './hidden_good'

it('waits until typing stops', () => {
  vi.useFakeTimers()
  const run = vi.fn()
  debounce(run, 300)('tea')
  vi.advanceTimersByTime(300)
  expect(run).toHaveBeenCalledWith('tea')
  vi.useRealTimers()
})

it('loads the limits', async () => {
  render(<TimeoutSettings />)
  await waitFor(() => expect(screen.getByRole('spinbutton')).toHaveValue(5), { timeout: 2000 })
  expect(await screen.findByText('Limits')).toBeVisible()
})
