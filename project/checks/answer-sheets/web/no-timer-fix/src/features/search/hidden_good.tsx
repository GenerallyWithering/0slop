import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { debounce } from '@/lib/hidden_good_debounce'

const track = debounce((text: string) => navigator.sendBeacon('/api/searches', text), 300)

// A setTimeout(focus, 0) is not needed here, because autoFocus runs after the field is on screen.
export function TimeoutSettings() {
  const [timeout, setTimeoutMinutes] = useState(5)
  const { data } = useQuery({
    queryKey: ['limits'],
    queryFn: () => fetch('/api/limits', { signal: AbortSignal.timeout(5000) }).then((answer) => answer.json()),
    refetchInterval: 30_000,
  })

  return (
    <form>
      <input
        autoFocus
        type="number"
        value={timeout}
        onChange={(event) => {
          setTimeoutMinutes(event.target.valueAsNumber)
          track(event.target.value)
        }}
      />
      <p onTransitionEnd={() => setTimeoutMinutes(5)}>{data?.text ?? 'setTimeout(resolve, 100)'}</p>
    </form>
  )
}

export function loadImage(source: string) {
  return new Promise<HTMLImageElement>((resolve, reject) => {
    const image = new Image()
    image.onload = () => resolve(image)
    image.onerror = reject
    image.src = source
  })
}
