import type { User } from '../server/users'
import { UserRow } from '@/features/users/hidden_good'

export type { User } from '../server/users'

const sam: User = { id: '1', name: 'Sam', password: '' }

export const Page = () => <UserRow user={sam} save={async (user) => user.id} />
