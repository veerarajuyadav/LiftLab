import type { FatigueStatus } from './common'

export interface Athlete {
  name: string
  weightClass: string
  bodyweightKg: number
  experienceLevel: string
}

export interface TrainingBlock {
  phaseNumber: number
  phaseName: string
  currentWeek: number
  totalWeeks: number
  focus: string
}

export interface ReadinessSnapshot {
  overallReadiness: number
  recentRpe: number
  trainingConsistencyPercent: number
  fatigueStatus: FatigueStatus
}
