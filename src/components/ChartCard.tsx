import type { ReactNode } from 'react'
import { SectionCard } from './SectionCard'

export function ChartCard({
  title,
  subtitle,
  action,
  children,
}: {
  title: string
  subtitle?: string
  action?: ReactNode
  children: ReactNode
}) {
  return (
    <SectionCard title={title} subtitle={subtitle} action={action}>
      <div className="h-64 w-full">{children}</div>
    </SectionCard>
  )
}
