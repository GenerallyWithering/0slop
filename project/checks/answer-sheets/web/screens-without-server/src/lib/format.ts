import type { User } from '@/server/users'

export const formatName = (name: User['name']) => name.trim()
export const serverUrl = 'https://example.com/server/users'
