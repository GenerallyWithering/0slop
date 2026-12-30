import { routes } from '@/app/routes' // BAD
import { queryClient } from '../app/query-client' // BAD

export const Header = () => (
  <a href={routes.song} onClick={() => queryClient.clear()}>
    Songs
  </a>
)
