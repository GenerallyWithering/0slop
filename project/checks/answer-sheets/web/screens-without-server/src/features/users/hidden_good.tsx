import type { User } from '@/server/users'
import type * as Database from '../../server/db'
import { ServerStatus } from '@/components/hidden_good_server_status'
import { formatName, serverUrl } from '@/lib/format'

type Saved = ReturnType<(typeof Database)['db']['save']>

// Names come from the api, because '@/server/users' cannot run in the browser.
export function UserRow({ user, save }: { user: User; save: (user: User) => Saved }) {
  const open = () => fetch('/api/users/' + user.id)
  return (
    <button onClick={() => save(user)} onFocus={open}>
      {formatName(user.name)} {serverUrl} <ServerStatus /> {"import { db } from '@/server/db'"}
    </button>
  )
}
