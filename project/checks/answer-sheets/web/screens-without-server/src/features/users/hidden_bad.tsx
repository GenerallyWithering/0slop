import { db } from '@/server/db' // BAD
import { hashPassword } from '../../server/password' // BAD
import '@/server/start' // BAD
import { type User, findUser } from '@/server/users' // BAD

export async function Profile({ id }: { id: string }) {
  const user: User = await findUser(id)
  const save = () => db.save({ ...user, password: hashPassword('secret') })
  return <button onClick={save}>{user.name}</button>
}
