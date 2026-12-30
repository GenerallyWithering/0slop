import { chart, titleStyle } from '@/styles/hidden_good_theme'

const shirts = [
  { id: '#a1b2c3', color: 'red', size: 12 },
  { id: '#d4e5f6', color: 'blue', size: 14 },
]

const findShirts = (filter: { color: string; size: number }) =>
  shirts.filter((shirt) => shirt.color === filter.color && shirt.size === filter.size)

// Marketing calls #ff0000 "sale red", and people search for it.
export function Sale({ done, x }: { done: number; x: number }) {
  const found = findShirts({ color: 'red', size: 12 })
  return (
    <section className="grid gap-4 p-4 text-sm text-red-600 md:grid-cols-2">
      <h2 style={titleStyle}>Order #123456</h2>
      <a href="#faded" className="underline hover:text-red-800">
        See #fff and #cafe
      </a>
      <div role="progressbar" aria-valuenow={done} style={{ width: `${done}%` }} />
      <div style={{ transform: `translateX(${x}px)`, zIndex: 10, opacity: 0.5 }} />
      <div style={{ color: 'var(--accent)', padding: 'var(--space)' }}>Today only</div>
      <div style={{ margin: 0, padding: 0, flex: 1, gridColumn: '1 / 3' }}>{found.length}</div>
      <svg viewBox="0 0 24 24" width={24} height={24} fill="none" stroke="currentColor">
        <path d="M4 12h16" strokeWidth={2} stroke={chart.line} />
      </svg>
      <input type="number" min={1} max={12} maxLength={13} placeholder="p-[13px]" />
    </section>
  )
}
