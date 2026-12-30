import { findUser } from '@/server/users'

export const GET = async (request: Request) => Response.json(await findUser(request.url))
