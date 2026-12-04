import type { Lift } from './common'

export interface ProgressPoint {
  week: string
  estimated1RM: number
}

export interface ProgressSeries {
  lift: Lift
  unit: 'kg'
  points: ProgressPoint[]
}

export interface VolumePoint {
  week: string
  volumeKg: number
}

export interface RpePoint {
  week: string
  averageRpe: number
}

export interface BestLift {
  lift: Lift
  weightKg: number
  reps: number
  date: string
}
