// @ts-nocheck // BAD
/* istanbul ignore file */ // BAD

export function save(text) {
  /* istanbul ignore else */ // BAD
  if (text) localStorage.setItem('text', text)
}

//eslint-disable-next-line // BAD
export var last = null

/* @ts-expect-error */ // BAD
export const size: string = 12

/* v8 ignore start */ // BAD
export const isMac = navigator.platform.startsWith('Mac')
