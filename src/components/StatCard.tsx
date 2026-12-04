import { Minus, TrendingDown, TrendingUp } from 'lucide-react'
import type { TrendDirection } from '../types/common'
import { cn } from '../lib/utils'

const TREND_ICON: Record<TrendDirection, typeof TrendingUp> = {
  up: TrendingUp,
  down: TrendingDown,
  flat: Minus,
}

const TREND_COLOR: Record<TrendDirection, string> = {
  up: 'text-success',
  down: 'text-danger',
  flat: 'text-text-muted',
}

export function StatCard({
  title,
  value,
  unit,
  secondaryLabel,
  secondaryValue,
  trend,
  trendLabel,
}: {
  title: string
  value: string
  unit?: string
  secondaryLabel: string
  secondaryValue: string
  trend: TrendDirection
  trendLabel: string
}) {
  const TrendIcon = TREND_ICON[trend]

  return (
    <div className="rounded-xl border border-border bg-surface p-5">
      <p className="text-xs font-semibold tracking-wide text-text-muted uppercase">{title}</p>
      <div className="mt-3 flex items-baseline gap-1">
        <span className="text-3xl font-semibold text-text">{value}</span>
        {unit && <span className="text-sm text-text-muted">{unit}</span>}
      </div>
      <p className="mt-1 text-xs text-text-faint">Estimated 1RM</p>

      <div className="mt-4 flex items-center justify-between border-t border-border pt-3">
        <div>
          <p className="text-xs text-text-faint">{secondaryLabel}</p>
          <p className="text-sm font-medium text-text">{secondaryValue}</p>
        </div>
        <div className={cn('flex items-center gap-1 text-xs font-medium', TREND_COLOR[trend])}>
          <TrendIcon size={14} />
          <span>{trendLabel}</span>
        </div>
      </div>
    </div>
  )
}
