export const total = (cents: number[]) => cents.reduce((sum, value) => sum + value, 0)
