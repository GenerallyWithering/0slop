export const useEffects = () => ({ stop: () => undefined })
export const useSoundEffect = (name: string) => () => new Audio(`/${name}.mp3`).play()
