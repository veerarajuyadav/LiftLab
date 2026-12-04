import type { ApiLift, ApiSession, ApiSet } from '../lib/api'

export function TrainingContextPicker({
  lift,
  sessions,
  sessionId,
  setId,
  onSessionChange,
  onSetChange,
}: {
  lift: ApiLift
  sessions: ApiSession[]
  sessionId: string
  setId: string
  onSessionChange: (value: string) => void
  onSetChange: (value: string) => void
}) {
  const availableSessions = sessions.filter((session) =>
    session.sets.some((set) => set.exercise.lift_type === lift),
  )
  const selectedSession = sessions.find((session) => String(session.id) === sessionId)
  const availableSets = selectedSession?.sets.filter((set) => set.exercise.lift_type === lift) ?? []
  const selectedSet = availableSets.find((set) => String(set.id) === setId)

  return (
    <div className="space-y-3">
      <label className="block text-xs text-text-muted">
        Training session
        <select
          value={sessionId}
          onChange={(event) => onSessionChange(event.target.value)}
          className="mt-1 w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-text"
        >
          <option value="">No session selected</option>
          {availableSessions.map((session) => (
            <option key={session.id} value={session.id}>
              Week {session.week_number} · {session.day} · {session.training_block.name}
            </option>
          ))}
        </select>
      </label>
      <label className="block text-xs text-text-muted">
        Set (optional)
        <select
          value={setId}
          onChange={(event) => onSetChange(event.target.value)}
          disabled={!selectedSession}
          className="mt-1 w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-text disabled:opacity-50"
        >
          <option value="">No set selected</option>
          {availableSets.map((set) => (
            <option key={set.id} value={set.id}>
              Set {set.set_number} · {formatSetSummary(set)} reps
            </option>
          ))}
        </select>
      </label>
      {selectedSession && (
        <TrainingContextSummary session={selectedSession} selectedSet={selectedSet ?? null} />
      )}
    </div>
  )
}

export function TrainingContextSummary({
  session,
  selectedSet,
}: {
  session: ApiSession
  selectedSet: ApiSet | null
}) {
  return (
    <div className="rounded-lg border border-border/70 bg-surface-2/50 p-3 text-xs text-text-muted">
      <p className="font-medium text-text">
        Week {session.week_number} · {session.day} · {session.training_block.name}
      </p>
      {session.training_block.phase != null && (
        <p className="mt-1">Phase {session.training_block.phase}</p>
      )}
      {selectedSet ? (
        <p className="mt-1">
          {selectedSet.exercise.name} ·{' '}
          {formatGroupSummary(selectedSet, session.sets)}
          {formatRpe(' · Target RPE ', selectedSet.target_rpe_min, selectedSet.target_rpe_max)}
          {formatRpe(' · Actual RPE ', selectedSet.actual_rpe_min, selectedSet.actual_rpe_max)}
        </p>
      ) : (
        <p className="mt-1">Session selected; no specific set assigned.</p>
      )}
    </div>
  )
}

function formatSetSummary(set: ApiSet): string {
  const load = set.actual_weight_kg ?? set.planned_weight_kg
  const reps = set.actual_reps ?? set.planned_reps
  return `${load == null ? 'Load unavailable' : `${load} kg`}${reps == null ? '' : ` × ${reps}`}`
}

function formatGroupSummary(set: ApiSet, sets: ApiSet[]): string {
  const load = set.actual_weight_kg ?? set.planned_weight_kg
  const reps = set.actual_reps ?? set.planned_reps
  const matchingSets = sets.filter((candidate) =>
    candidate.exercise.id === set.exercise.id
    && (candidate.actual_weight_kg ?? candidate.planned_weight_kg) === load
    && (candidate.actual_reps ?? candidate.planned_reps) === reps,
  )
  const count = matchingSets.length
  if (load == null || reps == null) return formatSetSummary(set)
  return `${load} kg · ${count} ${count === 1 ? 'set' : 'sets'} × ${reps} reps`
}

function formatRpe(label: string, minimum: number | null, maximum: number | null): string {
  if (minimum == null && maximum == null) return ''
  if (minimum == null || maximum == null || minimum === maximum) return `${label}${minimum ?? maximum}`
  return `${label}${minimum}–${maximum}`
}
