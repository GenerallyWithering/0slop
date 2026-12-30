import '../../songs/setup' // BAD
import { routes } from '../../../app/routes' // BAD

export { loadSongs } from '@/features/songs' // BAD
export * from './../../cart-summary/total' // BAD

export async function openSong() {
  const { play } = await import('@/features/songs/player') // BAD
  play(routes.song)
}
