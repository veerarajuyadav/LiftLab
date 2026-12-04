import type { SessionStatus } from './common'

export interface WorkingSet {
  label: string
  weightKg: number
  sets: number
  reps: number
  targetRpe: string
}

export interface TrainingDay {
  day: string
  mainLift: string
  sets: WorkingSet[]
  status: SessionStatus
}
