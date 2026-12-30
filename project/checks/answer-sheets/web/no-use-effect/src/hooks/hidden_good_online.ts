import * as React from 'react'
import { useEffect, useState } from 'react'

export function useOnline() {
  const [online, setOnline] = useState(navigator.onLine)
  useEffect(() => {
    const update = () => setOnline(navigator.onLine)
    window.addEventListener('online', update)
    return () => window.removeEventListener('online', update)
  }, [])
  return online
}

export function useTitle(title: string) {
  React.useLayoutEffect(() => {
    document.title = title
  }, [title])
}
