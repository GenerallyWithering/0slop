import { useCallback, useMemo, useState, useSyncExternalStore } from 'react'
import { useOnline, useTitle } from '@/hooks/hidden_good_online'
import { useConnection } from '@/lib/chat/hidden_good_connection'
import { useEffects, useSoundEffect } from './sounds'

// No useEffect here: the count follows from the messages, so it is worked out while drawing.
export function Chat({ room, messages }: { room: string; messages: string[] }) {
  const [draft, setDraft] = useState('')
  const online = useOnline()
  const unread = useMemo(() => messages.filter((message) => message.startsWith('*')), [messages])
  const dark = useSyncExternalStore(watchTheme, () => matchMedia('(prefers-color-scheme: dark)').matches)
  const scrollToEnd = useCallback((node: HTMLDivElement | null) => node?.scrollIntoView(), [])
  const effects = useEffects()
  const play = useSoundEffect('ping')
  useTitle(`${room} (${unread.length})`)
  useConnection(connectNothing)

  return (
    <form
      data-dark={dark}
      onSubmit={() => {
        play()
        effects.stop()
        setDraft('')
      }}
    >
      <input value={draft} disabled={!online} onChange={(event) => setDraft(event.target.value)} />
      <p>Tip: useEffect(() =&gt; ...) is a React hook</p>
      <div ref={scrollToEnd} key={messages.length} />
    </form>
  )
}

const connectNothing = () => () => undefined

function watchTheme(update: () => void) {
  const query = matchMedia('(prefers-color-scheme: dark)')
  query.addEventListener('change', update)
  return () => query.removeEventListener('change', update)
}
