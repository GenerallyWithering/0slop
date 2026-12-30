import { loadNames } from '@/lib/names' // BAD
import { addUser } from '@/lib/actions' // BAD
import { formatName } from '@/lib/format'

export async function Names() {
  const names = await loadNames()
  return <button onClick={() => addUser('Sam')}>{names.map(formatName).join(', ')}</button>
}
