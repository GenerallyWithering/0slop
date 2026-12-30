import * as React from 'react'
import { useEffect, useLayoutEffect, useRef, useState } from 'react'

export function Chat({ room, messages }: { room: string; messages: string[] }) {
  const end = useRef<HTMLDivElement>(null)
  const [count, setCount] = useState(0)

  useEffect(() => { // BAD
    setCount(messages.length)
  }, [messages])

  useLayoutEffect(() => { // BAD
    end.current?.scrollIntoView()
  })

  React.useEffect(() => { // BAD
    document.title = `${room} (${count})`
  }, [room, count])

  return <div ref={end}>{messages.join(', ')}</div>
}

function useRoom(room: string, connect: (room: string) => () => void) {
  useEffect(() => connect(room), [room, connect]) // BAD
}

export function Room({ room, connect }: { room: string; connect: (room: string) => () => void }) {
  useRoom(room, connect)
  return <h2>{room}</h2>
}
