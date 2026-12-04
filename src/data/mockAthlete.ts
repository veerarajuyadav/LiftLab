import type { Athlete, ReadinessSnapshot, TrainingBlock } from '../types/athlete'

export const athlete: Athlete = {
  name: 'Veera',
  weightClass: '83kg',
  bodyweightKg: 82.4,
  experienceLevel: 'Intermediate',
}

export const currentTrainingBlock: TrainingBlock = {
  phaseNumber: 3,
  phaseName: 'Strength Realization',
  currentWeek: 10,
  totalWeeks: 12,
  focus: 'Peaking',
}

export const readiness: ReadinessSnapshot = {
  overallReadiness: 78,
  recentRpe: 7.6,
  trainingConsistencyPercent: 92,
  fatigueStatus: 'moderate',
}
