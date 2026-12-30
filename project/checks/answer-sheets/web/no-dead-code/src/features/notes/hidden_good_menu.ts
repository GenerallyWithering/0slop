import { useState } from 'react'

function useNoteMenuState() {
  const [open, setOpen] = useState(false)
  return { open, toggle: () => setOpen(!open) }
}

export { useNoteMenuState as useNoteMenu }
