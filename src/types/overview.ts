import type { Lift, SessionStatus, TrendDirection } from './common'

export interface StrengthSummary {
  lift: Lift
  estimated1RM: number
  bestRecentSingle: number
  trend: TrendDirection
  trendLabel: string
}

export interface RecentSession {
  id: string
  date: string
  lift: Lift
  topSet: string
  rpe: string
  status: SessionStatus
}

export interface NextSessionPlan {
  lift: Lift
  primary: {
    weightKg: number
    reps: number
    sets: number
  }
  backoff: {
    weightKg: number
    sets: number
    reps: number
  }
  note: string
}

export interface WeeklyStrengthPoint {
  week: string
  squat: number
  bench: number
  deadlift: number
}
