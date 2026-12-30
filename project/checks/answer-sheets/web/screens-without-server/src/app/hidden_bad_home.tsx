import * as names from '../lib/names' // BAD
import { version } from '../server' // BAD

export const Home = () => <button onClick={() => names.loadNames()}>{version}</button>
