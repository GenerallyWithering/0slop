import type { User } from './users'

export const db = {
  all: async (): Promise<User[]> => [],
  save: async (user: User) => user.id,
}
