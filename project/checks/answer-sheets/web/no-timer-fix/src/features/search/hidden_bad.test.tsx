import { setTimeout } from 'node:timers/promises'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, it } from 'vitest'
import { Search } from './hidden_bad'

it('shows what was found', async () => {
  render(<Search load={async () => ['tea']} />)
  await userEvent.click(screen.getByRole('button'))
  await setTimeout(500) // BAD
  expect(screen.getByText('tea')).toBeVisible()
})
