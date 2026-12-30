export function onEveryMinute(update: () => void) {
  const timer = window.setInterval(update, 60_000)
  return () => window.clearInterval(timer)
}
