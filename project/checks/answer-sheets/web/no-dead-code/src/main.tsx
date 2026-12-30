import { lazy, StrictMode, Suspense } from 'react'
import { createRoot } from 'react-dom/client'
import { Badge, NoteCard } from './features/notes'
import openNotes, { type NoteId, saveNote } from './features/notes/hidden_bad'
import { formatDate } from './features/notes/hidden_bad_format'
import type { Theme } from './features/notes/hidden_good'
import * as time from './features/notes/hidden_good_time'
import * as size from './features/notes/hidden_bad_size'
import './features/notes/hidden_good_setup'

const Settings = lazy(() => import('./features/notes/hidden_good_settings'))
const theme: Theme = 'dark'
const first: NoteId = 'first'

saveNote(first, openNotes(first))

const root = document.getElementById('root')
if (root) {
  createRoot(root).render(
    <StrictMode>
      <Suspense>
        <NoteCard title={formatDate(time.now())} />
        <Badge text={`${time.zone} ${size.small}`} />
        <Settings theme={theme} />
      </Suspense>
    </StrictMode>,
  )
}
