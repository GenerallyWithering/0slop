import { Header } from '@/components/hidden_bad_header'
import { CartPage } from '@/features/cart/hidden_good'
import { SongCard } from '../features/songs/song-card'
import { routes } from './routes'

export const App = () => (
  <>
    <Header />
    <CartPage />
    <SongCard title={routes.song} />
  </>
)
