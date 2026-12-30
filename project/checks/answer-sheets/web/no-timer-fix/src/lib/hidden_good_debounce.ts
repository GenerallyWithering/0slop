export function debounce<Args extends unknown[]>(run: (...args: Args) => void, ms: number) {
  let timer: ReturnType<typeof setTimeout> | undefined
  return (...args: Args) => {
    clearTimeout(timer)
    timer = setTimeout(() => run(...args), ms)
  }
}

export function everyFrame(draw: (time: number) => void) {
  let frame = requestAnimationFrame(function next(time) {
    draw(time)
    frame = requestAnimationFrame(next)
  })
  return () => cancelAnimationFrame(frame)
}
