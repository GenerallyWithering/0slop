import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, test, vi } from 'vitest'
import { loadPage } from './hidden_good'
import { Player } from './player'

describe('skip button', () => {
  it('skips to the next song', async () => {
    const player = { skip: vi.fn(), only: false }
    render(<Player onSkip={player.skip} />)
    await userEvent.click(screen.getByRole('button', { name: 'Skip' }))
    expect(player.skip).toHaveBeenCalledOnce()
    player.skip()
  })

  it.each([
    { skip: 0, take: 10, first: 1 },
    { skip: 20, take: 10, first: 21 },
  ])('starts at $first when skip is $skip', ({ skip, take, first }) => {
    expect(loadPage({ skip, take })[0]).toBe(first)
  })

  test.concurrent('mentions it.skip and test.only in its name only', async () => {
    expect('it.skip(').toMatch(/\.skip\(/)
  })

  // Songs are skipped, not removed, so the queue keeps its length.
  test('todo list keeps its todo items', () => {
    const todo = ['buy tea']
    expect(todo.at(0)).toBe('buy tea')
  })
})

describe.each(['light', 'dark'])('in %s mode', (mode) => {
  it('has a label', () => {
    expect(mode).not.toBe('')
  })
})
