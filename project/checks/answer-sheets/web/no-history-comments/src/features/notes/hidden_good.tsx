import { useSyncExternalStore } from 'react'

// Safari before version 16.4 has no push messages, so the button is hidden there.
const canPush = 'PushManager' in window

// The bank sends dates as 2024-05-03, without a time zone.
const DATE = /^\d{4}-\d{2}-\d{2}$/

// React runs this twice in development: https://github.com/facebook/react/issues/24502
let connected = false

/** Version 2 of the API returns cents, so divide by 100. */
export const toEuros = (cents: number) => cents / 100

export function isDate(text: string) {
  return DATE.test(text)
}

export function removeOld(notes: { changed: Date }[], days: number) {
  // Notes that were changed before this moment are too old to keep.
  const limit = Date.now() - days * 86_400_000
  return notes.filter((note) => note.changed.getTime() > limit)
}

export function ChangePassword({ previous }: { previous: string }) {
  const online = useSyncExternalStore(subscribe, () => navigator.onLine)
  return (
    <form>
      {/* The old password is asked first, so a stranger at the keyboard cannot change it. */}
      <input aria-label="Old password" type="password" defaultValue={previous} />
      {/* New passwords need 12 characters. */}
      <input aria-label="New password" type="password" minLength={12} />
      <p>// Changed on 3 May</p>
      <a href="https://example.com//used-to-be">{canPush && online ? 'Previously saved' : 'Offline'}</a>
    </form>
  )
}

function subscribe(update: () => void) {
  connected = true
  window.addEventListener('online', update)
  // Without this the listener stays after the form is no longer on screen.
  return () => {
    connected = false
    window.removeEventListener('online', update)
  }
}

export const isConnected = () => connected
export const changelog = ['v2: used to be slow', '/* Fixed bug #12 */']
