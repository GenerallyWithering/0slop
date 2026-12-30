/** Accepts any order, in any state. */
export type Order =
  | { status: 'open'; cents: number }
  | { status: 'paid'; cents: number; paidAt: Date }

type Handlers = { [Key in Order['status']]: (order: Extract<Order, { status: Key }>) => string }

const labels: Record<Order['status'], string> = { open: 'Pay any time', paid: 'any' }

// Any value can come back from the server, so check it first.
export function isOrder(value: unknown): value is Order {
  return typeof value === 'object' && value !== null && 'status' in value && 'cents' in value
}

export async function loadOrders(): Promise<Order[]> {
  const response = await fetch('/api/orders')
  const data: unknown = await response.json()
  return Array.isArray(data) ? data.filter(isOrder) : []
}

export function describeOrder(order: Order): string {
  if (order.status === 'paid') return order.paidAt.toDateString()
  return labels[order.status]
}

export const handlers = {
  open: (order) => `${order.cents} to pay`,
  paid: (order) => order.paidAt.toISOString(),
} satisfies Handlers

export function firstOr<T>(items: readonly T[], fallback: T): T {
  return items[0] ?? fallback
}

export function company(any: { name?: string }): string {
  return any.name?.trim() ?? ''
}

export function searchText(): string {
  const field = document.querySelector<HTMLInputElement>('#search')
  return field?.value ?? ''
}

export const isMany = (orders: Order[]) => orders.some((order) => order.cents > 10_000)

export function messageOf(error: unknown): string {
  return error instanceof Error ? error.message : String(error)
}
