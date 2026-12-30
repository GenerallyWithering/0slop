import type { Song } from '@/features/songs/song' // BAD
import { SongCard } from '../songs/song-card' // BAD
import { queryClient } from '@/app/query-client' // BAD
import { price } from './price'

export function Cart({ songs }: { songs: Song[] }) {
  const clear = () => queryClient.clear()
  return (
    <section onDoubleClick={clear}>
      {songs.map((song) => (
        <SongCard key={song.title} title={`${song.title} ${price(1)}`} />
      ))}
    </section>
  )
}
