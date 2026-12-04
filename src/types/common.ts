export type Lift = 'squat' | 'bench' | 'deadlift' | 'other'

export type TrendDirection = 'up' | 'down' | 'flat'

export type SessionStatus = 'completed' | 'in-progress' | 'planned' | 'partial' | 'missed' | 'modified'

export type FatigueStatus = 'low' | 'moderate' | 'high'

export const LIFT_LABELS: Record<Lift, string> = {
  squat: 'Squat',
  bench: 'Bench',
  deadlift: 'Deadlift',
  other: 'Other',
}
