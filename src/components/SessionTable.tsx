import type { RecentSession } from '../types/overview'
import { LIFT_LABELS } from '../types/common'
import { Badge } from './Badge'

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

export function SessionTable({ sessions }: { sessions: RecentSession[] }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead>
          <tr className="border-b border-border text-xs tracking-wide text-text-faint uppercase">
            <th className="pb-2 font-medium">Date</th>
            <th className="pb-2 font-medium">Lift</th>
            <th className="pb-2 font-medium">Top set</th>
            <th className="pb-2 font-medium">RPE</th>
            <th className="pb-2 font-medium">Status</th>
          </tr>
        </thead>
        <tbody>
          {sessions.map((session) => (
            <tr key={session.id} className="border-b border-border last:border-0">
              <td className="py-3 text-text-muted">{session.date}</td>
              <td className="py-3 font-medium text-text">{LIFT_LABELS[session.lift]}</td>
              <td className="py-3 text-text">{session.topSet}</td>
              <td className="py-3 text-text-muted">{session.rpe}</td>
              <td className="py-3">
                <Badge variant={STATUS_VARIANT[session.status]}>{STATUS_LABEL[session.status]}</Badge>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
