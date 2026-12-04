import type { Lift } from './common'

export interface AnalysisMetric {
  label: string
  description: string
}

export interface LiftOption {
  value: Lift
  label: string
}
