export function whenPlayerIsReady(start: () => void) {
  const timer = setInterval(() => { // BAD
    if ('player' in window) {
      clearInterval(timer)
      start()
    }
  }, 50)
}

export async function uploadWithRetry(upload: () => Promise<boolean>) {
  for (let attempt = 0; attempt < 5; attempt++) {
    if (await upload()) return true
    await new Promise<void>((resolve) => {
      globalThis.setTimeout(resolve, 1000 * attempt) // BAD
    })
  }
  return false
}

export function measureAfterLayout(measure: () => void) {
  window.requestAnimationFrame(measure) // BAD
}
