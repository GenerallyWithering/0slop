export const small = 'small'
export const large = 'large' // BAD

const toRem = (pixels: number) => `${pixels / 16}rem`

export { toRem } // BAD
