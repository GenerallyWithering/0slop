import { findUser } from '@/server/users'

export const loadNames = async () => [(await findUser('1')).name]
