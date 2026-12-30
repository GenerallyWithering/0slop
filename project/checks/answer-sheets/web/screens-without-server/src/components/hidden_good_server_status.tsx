import { isServerUp } from '@/features/server/status'

export const ServerStatus = () => <button onClick={isServerUp}>Check the server</button>
