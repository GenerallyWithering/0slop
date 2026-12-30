import { useEffect as useReactEffect } from 'react'

export function useConnection(connect: () => () => void) {
  useReactEffect(() => connect(), [connect])
}
