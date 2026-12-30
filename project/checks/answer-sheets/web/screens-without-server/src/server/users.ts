import { db } from './db'

export type User = { id: string; name: string; password: string }

export async function findUser(id: string): Promise<User> {
  const users = await db.all()
  return users.find((user) => user.id === id) ?? { id, name: '', password: '' }
}
