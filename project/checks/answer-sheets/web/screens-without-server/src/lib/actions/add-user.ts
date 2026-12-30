import { db } from '../../server/db'

export const addUser = (name: string) => db.save({ id: name, name, password: '' })
