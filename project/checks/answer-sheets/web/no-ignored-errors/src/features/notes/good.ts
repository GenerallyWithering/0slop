export async function save(send: () => Promise<void>, show: (error: unknown) => void) {
  try {
    await send()
  } catch (error) {
    show(error)
  }
}

export function stop(reader: ReadableStreamDefaultReader) {
  void reader.cancel().catch(() => {})
}
