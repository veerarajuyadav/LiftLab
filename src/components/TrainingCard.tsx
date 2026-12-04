import type { TrainingDay } from '../types/training'
import { Badge } from './Badge'
import { cn } from '../lib/utils'

const STATUS_VARIANT = {
  completed: 'success',
  'in-progress': 'accent',
  planned: 'neutral',
  partial: 'warning',
  missed: 'danger',
  modified: 'accent',
} as const

const STATUS_LABEL = {
  completed: 'Completed',
  'in-progress': 'In progress',
  planned: 'Planned',
  partial: 'Partial',
  missed: 'Missed',
  modified: 'Modified',
} as const

export function TrainingCard({ day }: { day: TrainingDay }) {
  const isRestDay = day.sets.length === 0

  return (
    <div
      className={cn(
        'flex flex-col rounded-xl border border-border bg-surface p-4',
        isRestDay && 'bg-surface/60',
      )}
    >
      <div className="flex items-start justify-between gap-2">
        <p className="text-xs font-semibold tracking-wide text-text-muted uppercase">{day.day}</p>
        <Badge variant={STATUS_VARIANT[day.status]}>{STATUS_LABEL[day.status]}</Badge>
      </div>
      <p className="mt-2 text-base font-semibold text-text">{day.mainLift}</p>

      {isRestDay ? (
        <p className="mt-3 text-sm text-text-faint">No programmed training.</p>
      ) : (
        <div className="mt-3 space-y-2 border-t border-border pt-3">
          {day.sets.map((set) => (
            <div key={set.label} className="flex items-center justify-between text-sm">
              <span className="text-text-muted">{set.label}</span>
              <span className="font-medium text-text">
                {set.weightKg} kg x {set.sets} x {set.reps}
                <span className="ml-1 text-xs text-text-faint">RPE {set.targetRpe}</span>
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
