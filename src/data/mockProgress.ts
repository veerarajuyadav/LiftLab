import type { BestLift, ProgressSeries, RpePoint, VolumePoint } from '../types/progress'

export const squatProgress: ProgressSeries = {
  lift: 'squat',
  unit: 'kg',
  points: [
    { week: 'Wk 1', estimated1RM: 132 },
    { week: 'Wk 3', estimated1RM: 135 },
    { week: 'Wk 5', estimated1RM: 138 },
    { week: 'Wk 7', estimated1RM: 141 },
    { week: 'Wk 9', estimated1RM: 143 },
    { week: 'Wk 10', estimated1RM: 145 },
  ],
}

export const benchProgress: ProgressSeries = {
  lift: 'bench',
  unit: 'kg',
  points: [
    { week: 'Wk 1', estimated1RM: 100 },
    { week: 'Wk 3', estimated1RM: 102 },
    { week: 'Wk 5', estimated1RM: 103 },
    { week: 'Wk 7', estimated1RM: 104 },
    { week: 'Wk 9', estimated1RM: 105 },
    { week: 'Wk 10', estimated1RM: 105 },
  ],
}

export const deadliftProgress: ProgressSeries = {
  lift: 'deadlift',
  unit: 'kg',
  points: [
    { week: 'Wk 1', estimated1RM: 205 },
    { week: 'Wk 3', estimated1RM: 210 },
    { week: 'Wk 5', estimated1RM: 213 },
    { week: 'Wk 7', estimated1RM: 216 },
    { week: 'Wk 9', estimated1RM: 218 },
    { week: 'Wk 10', estimated1RM: 220 },
  ],
}

export const totalProgress = {
  unit: 'kg' as const,
  points: squatProgress.points.map((point, index) => ({
    week: point.week,
    estimated1RM:
      point.estimated1RM + benchProgress.points[index].estimated1RM + deadliftProgress.points[index].estimated1RM,
  })),
}

export const volumeTrend: VolumePoint[] = [
  { week: 'Wk 5', volumeKg: 9800 },
  { week: 'Wk 6', volumeKg: 10200 },
  { week: 'Wk 7', volumeKg: 9600 },
  { week: 'Wk 8', volumeKg: 8800 },
  { week: 'Wk 9', volumeKg: 8200 },
  { week: 'Wk 10', volumeKg: 7400 },
]

export const rpeTrend: RpePoint[] = [
  { week: 'Wk 5', averageRpe: 7.2 },
  { week: 'Wk 6', averageRpe: 7.4 },
  { week: 'Wk 7', averageRpe: 7.6 },
  { week: 'Wk 8', averageRpe: 7.8 },
  { week: 'Wk 9', averageRpe: 7.9 },
  { week: 'Wk 10', averageRpe: 7.6 },
]

export const bestLifts: BestLift[] = [
  { lift: 'squat', weightKg: 140, reps: 1, date: '2026-11-15' },
  { lift: 'bench', weightKg: 105, reps: 1, date: '2026-11-26' },
  { lift: 'deadlift', weightKg: 220, reps: 1, date: '2026-11-08' },
]
