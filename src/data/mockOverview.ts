import type { NextSessionPlan, RecentSession, StrengthSummary, WeeklyStrengthPoint } from '../types/overview'

export const strengthSummaries: StrengthSummary[] = [
  {
    lift: 'squat',
    estimated1RM: 145,
    bestRecentSingle: 140,
    trend: 'up',
    trendLabel: '+2.5 kg / 4 wks',
  },
  {
    lift: 'bench',
    estimated1RM: 105,
    bestRecentSingle: 105,
    trend: 'flat',
    trendLabel: 'Stable / 4 wks',
  },
  {
    lift: 'deadlift',
    estimated1RM: 220,
    bestRecentSingle: 220,
    trend: 'up',
    trendLabel: '+5 kg / 4 wks',
  },
]

export const recentSessions: RecentSession[] = [
  {
    id: 'rs-1',
    date: '2026-11-28',
    lift: 'squat',
    topSet: '130 kg x 2',
    rpe: '7-8',
    status: 'completed',
  },
  {
    id: 'rs-2',
    date: '2026-11-26',
    lift: 'bench',
    topSet: '105 kg x 1',
    rpe: '9',
    status: 'completed',
  },
  {
    id: 'rs-3',
    date: '2026-11-24',
    lift: 'deadlift',
    topSet: '170 kg x 1',
    rpe: '6-7',
    status: 'completed',
  },
  {
    id: 'rs-4',
    date: '2026-11-22',
    lift: 'squat',
    topSet: '125 kg x 3',
    rpe: '7',
    status: 'completed',
  },
]

export const nextSession: NextSessionPlan = {
  lift: 'squat',
  primary: {
    weightKg: 130,
    reps: 1,
    sets: 1,
  },
  backoff: {
    weightKg: 110,
    sets: 2,
    reps: 3,
  },
  note: 'Adjust based on actual RPE and technique.',
}

export const weeklyStrengthTrend: WeeklyStrengthPoint[] = [
  { week: 'Wk 1', squat: 132, bench: 100, deadlift: 205 },
  { week: 'Wk 2', squat: 134, bench: 101, deadlift: 207 },
  { week: 'Wk 3', squat: 135, bench: 102, deadlift: 210 },
  { week: 'Wk 4', squat: 137, bench: 103, deadlift: 212 },
  { week: 'Wk 5', squat: 138, bench: 103, deadlift: 213 },
  { week: 'Wk 6', squat: 140, bench: 104, deadlift: 215 },
  { week: 'Wk 7', squat: 141, bench: 104, deadlift: 216 },
  { week: 'Wk 8', squat: 142, bench: 105, deadlift: 217 },
  { week: 'Wk 9', squat: 143, bench: 105, deadlift: 218 },
  { week: 'Wk 10', squat: 145, bench: 105, deadlift: 220 },
]
