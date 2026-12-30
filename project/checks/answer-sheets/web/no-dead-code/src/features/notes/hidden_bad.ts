export type NoteId = string

export type NoteColor = 'yellow' | 'blue' // BAD

export interface NoteFilter { // BAD
  text: string
}

export const STORAGE_KEY = 'notes' // BAD

export function saveNote(id: NoteId, text: string) {
  localStorage.setItem(`${STORAGE_KEY}/${id}`, text)
}

export function deleteNote(id: NoteId) { // BAD
  localStorage.removeItem(id)
}

export const archiveNote = async (id: NoteId) => { // BAD
  await fetch(`/api/notes/${id}/archive`, { method: 'POST' })
}

export class NoteError extends Error {} // BAD

export default function openNotes(id: NoteId) {
  return localStorage.getItem(id) ?? 'Remember to call deleteNote'
}
