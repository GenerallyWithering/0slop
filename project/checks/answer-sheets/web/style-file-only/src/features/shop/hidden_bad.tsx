import type { CSSProperties } from 'react'
import { cn } from '@/lib/cn'

const titleStyle: CSSProperties = { fontSize: 22 } // BAD

export function Product({ name, sold, wide }: { name: string; sold: boolean; wide: boolean }) {
  return (
    <article>
      <h2 style={titleStyle}>{name}</h2>
      <p style={{ color: '#f00' }}>Sold out</p> {/* BAD */}
      <p style={{ padding: 12 }}>Free delivery</p> {/* BAD */}
      <p style={{ margin: '0 8px' }}>Ships today</p> {/* BAD */}
      <p style={{ fontFamily: 'Helvetica' }}>Made in Italy</p> {/* BAD */}
      <p style={{ width: '100%', background: sold ? 'rgb(240, 240, 240)' : undefined }}>Size</p> {/* BAD */}
      <p className="text-[#ff0000]">Last one</p> {/* BAD */}
      <p className="mt-2 p-[13px] text-sm">Reviews</p> {/* BAD */}
      <p className="text-[15px] font-medium">Details</p> {/* BAD */}
      <button
        type="button"
        className={cn('rounded px-4', wide && 'hover:bg-[rgb(20,60,200)]')} // BAD
      >
        Buy
      </button>
      <div className={`flex ${wide ? 'gap-[18px]' : 'gap-2'}`}>Colors</div> {/* BAD */}
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M4 12h16" stroke="#e11d48" /> {/* BAD */}
      </svg>
    </article>
  )
}
