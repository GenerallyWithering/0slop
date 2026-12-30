import { useEffect as onMount, useRef } from 'react' // BAD
import R from 'react'

export function Dialog({ title }: { title: string }) {
  const dialog = useRef<HTMLDialogElement>(null)

  onMount(() => {
    dialog.current?.showModal()
  }, [])

  R.useLayoutEffect(() => { // BAD
    dialog.current?.scrollTo(0, 0)
  }, [title])

  return <dialog ref={dialog}>{title}</dialog>
}
