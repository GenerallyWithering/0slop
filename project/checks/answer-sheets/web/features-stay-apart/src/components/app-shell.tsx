import type { ReactNode } from 'react'

export const AppShell = ({ title, children }: { title: string; children: ReactNode }) => (
  <main aria-label={title}>{children}</main>
)
