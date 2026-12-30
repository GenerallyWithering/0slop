// @ts-check

// prettier-ignore
const grid = [
  1, 0, 0,
  0, 1, 0,
  0, 0, 1,
]

const MARKERS = ['eslint-disable', '// @ts-ignore', '/* istanbul ignore next */']
const PATTERN = /\/[/*]\s*(eslint-disable|@ts-(ignore|nocheck))/

// ESLint and TypeScript both run when a file is saved.
export function countMarkers(source: string) {
  return source.split('\n').filter((line) => PATTERN.test(line)).length
}

// Ignore the error when the file is gone, since there is nothing left to show.
export function openFile(read: () => string) {
  return read() || `
    // eslint-disable-next-line no-console
    /* v8 ignore next */
  `
}

// Disable the button until the text has changed.
export function SaveButton({ changed }: { changed: boolean }) {
  return (
    <div>
      {/* prettier-ignore */}
      <button type="button" disabled={!changed}>Save  file</button>
      <p>Lines with // @ts-expect-error are listed here: {MARKERS.join(', ')}</p>
      <a href="https://example.com//eslint-disable">{grid.length}</a>
    </div>
  )
}
