export async function save(send: () => Promise<void>) {
  try {
    await send()
  } catch {} // BAD
}

export function load(read: () => Promise<string>) {
  return read().catch(() => {}) // BAD
}
