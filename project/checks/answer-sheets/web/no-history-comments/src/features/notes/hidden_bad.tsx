import { useState } from 'react'

// Changed on 3 May: notes are sorted by title // BAD
const byTitle = (a: string, b: string) => a.localeCompare(b)

const PAGE_SIZE = 25 // was 50 before // BAD

/* Previously this was a class component. */ // BAD
export function NoteList({ notes }: { notes: string[] }) {
  // v2: keep the search text in state // BAD
  const [search, setSearch] = useState('')
  // We no longer filter on the server. // BAD
  const found = notes.filter((note) => note.includes(search))

  return (
    <section>
      {/* NEW: search field */} {/* BAD */}
      <input aria-label="Search" value={search} onChange={(event) => setSearch(event.target.value)} />
      {/* This used to be a table */} {/* BAD */}
      <ul>
        {found
          .sort(byTitle)
          .slice(0, PAGE_SIZE)
          .map((note) => (
            <li key={note}>{note}</li>
          ))}
      </ul>
    </section>
  )
}

// Fixed bug #12 where empty notes crashed the page // BAD
export function firstLine(note: string) {
  return note.split('\n')[0] ?? ''
}

// As requested by Robin, dates are shown without the year. // BAD
export function shortDate(date: Date) {
  return date.toLocaleDateString('en', { day: 'numeric', month: 'short' })
}

// Renamed from getNoteCount // BAD
export const countNotes = (notes: string[]) => notes.length
