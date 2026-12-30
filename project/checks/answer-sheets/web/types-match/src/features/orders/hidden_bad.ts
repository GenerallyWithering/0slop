export type Order = { id: string; cents: number; note?: string }
type Status = 'open' | 'paid'

export function parseOrder(data: any): Order { // BAD
  return { id: String(data.id), cents: Number(data.cents) }
}

export const cache = new Map<string, any>() // BAD

export function countWords(order: Order): number {
  return order.note.split(' ').length // BAD
}

export function total(orders: Order[]): number {
  return orders.map((order) => order.cents).join('+') // BAD
}

export function newest(orders: Order[]): Order {
  return orders.find((order) => order.cents > 0) // BAD
}

export async function loadOrder(id: string): Promise<Order> {
  const response = await fetch(`/api/orders/${id}`)
  return (await response.json()) as any // BAD
}

export const status: Status = 'payed' // BAD

export const sample: Order = { id: 7, cents: 1200 } // BAD

export function groupBy(orders: Order[], key: (order: Order) => string) {
  const groups: Record<string, any[]> = {} // BAD
  for (const order of orders) (groups[key(order)] ??= []).push(order)
  return groups
}

export function emailField(): string {
  return document.querySelector('input').value // BAD
}

export function onError(callback: (...details: any[]) => void) { // BAD
  callback('failed')
}

export const later = setTimeout(loadOrder, '100') // BAD
