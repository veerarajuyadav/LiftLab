import { useEffect, useState } from 'react'
import { SectionCard } from './SectionCard'
import {
  createRecoveryCheckIn,
  getAthlete,
  getRecoverySummary,
  type ApiRecoveryCheckInInput,
  type ApiRecoverySummary,
} from '../lib/api'

const today = new Date().toISOString().slice(0, 10)

type FormState = {
  sleep_hours: string
  sleep_quality: string
  readiness: string
  training_readiness: string
  soreness: string
  energy: string
  stress: string
  motivation: string
  pain_present: boolean
  pain_severity: string
  pain_location: string
  notes: string
}

const initialForm: FormState = {
  sleep_hours: '',
  sleep_quality: '',
  readiness: '',
  training_readiness: '',
  soreness: '',
  energy: '',
  stress: '',
  motivation: '',
  pain_present: false,
  pain_severity: '',
  pain_location: '',
  notes: '',
}

function numberOrNull(value: string): number | null {
  return value === '' ? null : Number(value)
}

export function ReadinessCheckIn() {
  const [athleteId, setAthleteId] = useState<number | null>(null)
  const [summary, setSummary] = useState<ApiRecoverySummary | null>(null)
  const [form, setForm] = useState<FormState>(initialForm)
  const [message, setMessage] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    getAthlete()
      .then((athlete) => {
        setAthleteId(athlete.id)
        return getRecoverySummary(athlete.id)
      })
      .then(setSummary)
      .catch((requestError: unknown) => {
        setError(requestError instanceof Error ? requestError.message : 'Unable to load readiness data.')
      })
  }, [])

  function update(field: keyof FormState, value: string | boolean) {
    setForm((current) => ({ ...current, [field]: value }))
  }

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (athleteId == null) return
    setSaving(true)
    setError(null)
    setMessage(null)
    const values: ApiRecoveryCheckInInput = {
      check_in_date: today,
      sleep_hours: numberOrNull(form.sleep_hours),
      sleep_quality: numberOrNull(form.sleep_quality),
      readiness: numberOrNull(form.readiness),
      training_readiness: numberOrNull(form.training_readiness),
      soreness: numberOrNull(form.soreness),
      energy: numberOrNull(form.energy),
      stress: numberOrNull(form.stress),
      motivation: numberOrNull(form.motivation),
      pain_present: form.pain_present,
      pain_severity: form.pain_present ? numberOrNull(form.pain_severity) : null,
      pain_location: form.pain_present ? form.pain_location || null : null,
      notes: form.notes || null,
    }
    try {
      await createRecoveryCheckIn(athleteId, values)
      setSummary(await getRecoverySummary(athleteId))
      setMessage('Today’s check-in was saved.')
    } catch (requestError: unknown) {
      setError(requestError instanceof Error ? requestError.message : 'Unable to save check-in.')
    } finally {
      setSaving(false)
    }
  }

  const field = (label: string, key: keyof FormState, type = 'number') => (
    <label className="space-y-1 text-xs text-text-muted">
      <span>{label}</span>
      <input
        type={type}
        min={type === 'number' ? (key === 'pain_severity' ? 0 : key === 'sleep_hours' ? 0 : 1) : undefined}
        max={type === 'number' ? 10 : undefined}
        step={key === 'sleep_hours' ? 0.1 : 1}
        value={form[key] as string}
        onChange={(event) => update(key, event.target.value)}
        className="w-full rounded-lg border border-border bg-surface-2 px-3 py-2 text-sm text-text"
      />
    </label>
  )

  return (
    <SectionCard title="Athlete readiness check-in" subtitle="Athlete-reported context for today's training decision">
      <form onSubmit={submit} className="space-y-4">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {field('Sleep (hours)', 'sleep_hours')}
          {field('Sleep quality (1–10)', 'sleep_quality')}
          {field('Readiness (1–10)', 'readiness')}
          {field('Training readiness (1–10)', 'training_readiness')}
          {field('Soreness (1–10)', 'soreness')}
          {field('Energy (1–10)', 'energy')}
          {field('Stress (1–10)', 'stress')}
          {field('Motivation (1–10)', 'motivation')}
        </div>
        <label className="flex items-center gap-2 text-sm text-text-muted">
          <input type="checkbox" checked={form.pain_present} onChange={(event) => update('pain_present', event.target.checked)} />
          Pain present
        </label>
        {form.pain_present && (
          <div className="grid gap-3 sm:grid-cols-2">
            {field('Pain severity (0–10)', 'pain_severity')}
            {field('Location', 'pain_location', 'text')}
          </div>
        )}
        {field('Notes', 'notes', 'text')}
        <div className="flex flex-wrap items-center gap-3">
          <button type="submit" disabled={saving || athleteId == null} className="rounded-lg bg-accent px-4 py-2 text-sm font-medium text-white disabled:opacity-50">
            {saving ? 'Saving…' : 'Save check-in'}
          </button>
          {message && <span className="text-xs text-accent-strong">{message}</span>}
          {error && <span className="text-xs text-danger">{error}</span>}
        </div>
      </form>
      {summary && (
        <div className="mt-5 rounded-lg border border-border bg-surface-2/40 p-3 text-sm">
          <div className="flex items-center justify-between">
            <span className="text-text-muted">Today's readiness context</span>
            <span className="font-semibold text-text">{summary.status}</span>
          </div>
          <p className="mt-2 text-xs text-text-faint">{summary.classification_basis}</p>
          <p className="mt-2 text-xs text-text-muted">
            {summary.check_in_count} check-in{summary.check_in_count === 1 ? '' : 's'} in the last 7 days ·
            {' '}sleep {summary.sleep.average_hours ?? '—'} h · readiness {summary.readiness.average ?? '—'} ·
            {' '}soreness {summary.soreness.average ?? '—'}
          </p>
        </div>
      )}
    </SectionCard>
  )
}
