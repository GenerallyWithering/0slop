/* eslint-disable react/no-danger */ // BAD
import { useState } from 'react'
// @ts-ignore // BAD
import { highlight } from 'old-highlighter'

export function Editor({ html }: { html: string }) {
  const [text, setText] = useState(html)
  // eslint-disable-next-line no-console -- handy while testing // BAD
  console.log(text)
  // @ts-expect-error the types are wrong here // BAD
  const lines: number = highlight(text)

  const items = [1, 2, 3].map((item) => <li key={Math.random()}>{item}</li>) // eslint-disable-line // BAD

  /* v8 ignore next 3 */ // BAD
  if (lines < 0) {
    return null
  }

  return (
    <div>
      {/* eslint-disable-next-line jsx-a11y/no-autofocus */} {/* BAD */}
      <input autoFocus value={text} onChange={(event) => setText(event.target.value)} />
      {/* @ts-ignore */} {/* BAD */}
      <ul type={5}>{items}</ul>
    </div>
  )
}
