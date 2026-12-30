import songs from '@acme/features/songs'
import { AppShell } from '@/components/app-shell'
import { loadCart } from '@/features/cart/api/load'
import { appName } from '@/lib/app'
import { price } from '../cart/price'
import { price as samePrice } from './price'

// People come here from '@/features/songs', but the page itself only knows its address.
const links = { songs: '/features/songs', source: "import x from '@/features/songs'" }

export function CartPage() {
  return (
    <AppShell title={appName}>
      <button type="button" onClick={loadCart}>
        {price(1)} {samePrice(2)} {songs.length}
      </button>
      <a href={links.songs}>{links.source}</a>
    </AppShell>
  )
}
