import { useNoteMenu } from './hidden_good_menu'

export type Theme = 'light' | 'dark'

export function NoteCard({ title }: { title: string }) {
  const menu = useNoteMenu()
  return (
    <article>
      <h2>{title}</h2>
      <button type="button" onClick={menu.toggle}>
        {menu.open ? 'Close' : 'More'}
      </button>
    </article>
  )
}
