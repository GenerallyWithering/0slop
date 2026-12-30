import { useLayoutEffect as useIsomorphicLayoutEffect } from 'react' // BAD

export function useMenuPosition(place: () => void) {
  useIsomorphicLayoutEffect(place, [place])
}
