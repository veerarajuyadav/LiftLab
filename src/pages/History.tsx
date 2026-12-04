import { useEffect, useMemo, useState } from 'react'
import { Badge } from '../components/Badge'
import { SectionCard } from '../components/SectionCard'
import { getSessions, type ApiSession } from '../lib/api'
import { LIFT_LABELS } from '../types/common'
import type { HistorySession } from '../types/history'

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

const LIFT_FILTERS = ['all', 'squat', 'bench', 'deadlift', 'other'] as const
export function History() {
  const [liftFilter, setLiftFilter] = useState<(typeof LIFT_FILTERS)[number]>('all')
  const [phaseFilter, setPhaseFilter] = useState<string>('all')
  const [sessions, setSessions] = useState<HistorySession[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let isCurrent = true
    getSessions()
      .then((apiSessions) => {
        if (!isCurrent) return
        setSessions(apiSessions.map(toHistorySession))
        setIsLoading(false)
      })
      .catch((requestError: unknown) => {
        if (!isCurrent) return
        setError(requestError instanceof Error ? requestError.message : 'Unable to load sessions.')
        setIsLoading(false)
      })

    return () => {
      isCurrent = false
    }
  }, [])

  const phaseFilters = useMemo(() => Array.from(new Set(sessions.map((s) => s.phase))), [sessions])

  const filtered = useMemo(
    () =>
      sessions.filter((session) => {
        if (liftFilter !== 'all' && session.lift !== liftFilter) return false
        if (phaseFilter !== 'all' && session.phase !== phaseFilter) return false
        return true
      }),
    [liftFilter, phaseFilter, sessions],
  )

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-semibold text-text">History</h2>
        <p className="mt-1 text-sm text-text-muted">Training log across phases.</p>
      </div>

      <SectionCard>
        <div className="flex flex-wrap gap-3">
          <div>
            <label className="mb-1 block text-xs text-text-faint">Lift</label>
            <select
              value={liftFilter}
              onChange={(event) => setLiftFilter(event.target.value as (typeof LIFT_FILTERS)[number])}
              className="rounded-lg border border-border bg-surface-2 px-3 py-1.5 text-sm text-text"
            >
              {LIFT_FILTERS.map((lift) => (
                <option key={lift} value={lift}>
                  {lift === 'all' ? 'All lifts' : LIFT_LABELS[lift]}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs text-text-faint">Training phase</label>
            <select
              value={phaseFilter}
              onChange={(event) => setPhaseFilter(event.target.value)}
              className="rounded-lg border border-border bg-surface-2 px-3 py-1.5 text-sm text-text"
            >
              <option value="all">All phases</option>
              {phaseFilters.map((phase) => (
                <option key={phase} value={phase}>
                  {phase}
                </option>
              ))}
            </select>
          </div>
        </div>
      </SectionCard>

      <SectionCard title="Training log" subtitle={`${filtered.length} sessions`}>
        {isLoading ? (
          <p className="py-6 text-sm text-text-muted">Loading sessions from the local database...</p>
        ) : error ? (
          <p className="rounded-lg border border-danger/30 bg-danger/10 p-4 text-sm text-danger">
            Unable to load local sessions: {error}
          </p>
        ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-border text-xs tracking-wide text-text-faint uppercase">
                <th className="pb-2 font-medium">Date</th>
                <th className="pb-2 font-medium">Lift</th>
                <th className="pb-2 font-medium">Top set</th>
                <th className="pb-2 font-medium">RPE</th>
                <th className="pb-2 font-medium">Phase</th>
                <th className="pb-2 font-medium">Status</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((session) => (
                <tr key={session.id} className="border-b border-border last:border-0">
                  <td className="py-3 text-text-muted">{session.date}</td>
                  <td className="py-3 font-medium text-text">{LIFT_LABELS[session.lift]}</td>
                  <td className="py-3 text-text">{session.topSet}</td>
                  <td className="py-3 text-text-muted">{session.rpe}</td>
                  <td className="py-3 text-text-muted">{session.phase}</td>
                  <td className="py-3">
                    <Badge variant={STATUS_VARIANT[session.status]}>{STATUS_LABEL[session.status]}</Badge>
                  </td>
                </tr>
              ))}
              {filtered.length === 0 && (
                <tr>
                  <td colSpan={6} className="py-6 text-center text-text-faint">
                    No sessions match the selected filters.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
        )}
      </SectionCard>
    </div>
  )
}

function toHistorySession(session: ApiSession): HistorySession {
  const topSet = session.sets[0]
  return {
    id: String(session.id),
    date: session.date ?? 'Date not recorded',
    lift: topSet?.exercise.lift_type ?? 'squat',
    topSet:
      topSet?.actual_weight_kg != null && topSet.actual_reps != null
        ? `${topSet.actual_weight_kg} kg x ${topSet.actual_reps}`
        : 'No actual set recorded',
    rpe: formatRpe(topSet?.actual_rpe_min, topSet?.actual_rpe_max),
    phase:
      session.training_block.phase == null
        ? `Phase not specified - Wk ${session.week_number}`
        : `Phase ${session.training_block.phase} - Wk ${session.week_number}`,
    status: session.status,
  }

  function formatRpe(min: number | null | undefined, max: number | null | undefined): string {
    if (min == null) return '—'
    if (max == null || min === max) return String(min)
    return `${min}-${max}`
  }
}
