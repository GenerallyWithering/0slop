import { total } from '@/features/cart-summary/total'

export const line = (cents: number[]) => `Total: ${total(cents)}`
