import { useRef, useState } from 'react'

const wait = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms)) // BAD

export function Search({ load }: { load: (text: string) => Promise<string[]> }) {
  const field = useRef<HTMLInputElement>(null)
  const [open, setOpen] = useState(false)
  const [found, setFound] = useState<string[]>([])

  function show() {
    setOpen(true)
    setTimeout(() => field.current?.focus(), 0) // BAD
  }

  async function search(text: string) {
    await wait(300)
    setFound(await load(text))
    requestAnimationFrame(() => { // BAD
      field.current?.scrollIntoView()
    })
  }

  return (
    <div>
      <button
        type="button"
        onClick={() => {
          setOpen(false)
          window.setTimeout(show, 100) // BAD
        }}
      >
        Search
      </button>
      {open && <input ref={field} onChange={(event) => search(event.target.value)} />}
      {found.join(', ')}
    </div>
  )
}
