import type { AnalysisMetric, LiftOption } from '../types/analyze'

export const liftOptions: LiftOption[] = [
  { value: 'squat', label: 'Squat' },
  { value: 'bench', label: 'Bench Press' },
  { value: 'deadlift', label: 'Deadlift' },
]

export const analysisMetrics: AnalysisMetric[] = [
  { label: 'Rep count', description: 'Automatic rep detection from video' },
  { label: 'Aggregate depth', description: 'Mean bottom joint-angle summary across detected reps' },
  { label: 'Bar path', description: 'Horizontal and vertical bar trajectory' },
  { label: 'Mean velocity', description: 'Average concentric velocity' },
  { label: 'Peak velocity', description: 'Maximum concentric velocity' },
  { label: 'Technique score', description: 'Composite form rating' },
  { label: 'Rep consistency', description: 'Variance across working reps' },
]
