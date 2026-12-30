export { findUser } from '@/server/users' // BAD

export async function exportUsers() {
  const { db } = await import('../server/db') // BAD
  return JSON.stringify(await db.all())
}
