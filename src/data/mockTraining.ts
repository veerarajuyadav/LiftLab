import type { TrainingDay } from '../types/training'

export const weeklyTraining: TrainingDay[] = [
  {
    day: 'Monday',
    mainLift: 'Bench Press',
    status: 'completed',
    sets: [
      { label: 'Top set', weightKg: 100, sets: 3, reps: 3, targetRpe: '8' },
      { label: 'Backoff', weightKg: 85, sets: 3, reps: 5, targetRpe: '7' },
    ],
  },
  {
    day: 'Tuesday',
    mainLift: 'Squat',
    status: 'completed',
    sets: [
      { label: 'Top set', weightKg: 130, sets: 2, reps: 2, targetRpe: '8' },
      { label: 'Backoff', weightKg: 110, sets: 3, reps: 3, targetRpe: '7' },
    ],
  },
  {
    day: 'Wednesday',
    mainLift: 'Upper Body Accessory',
    status: 'completed',
    sets: [
      { label: 'Overhead press', weightKg: 55, sets: 4, reps: 6, targetRpe: '7' },
      { label: 'Row', weightKg: 80, sets: 4, reps: 8, targetRpe: '7' },
    ],
  },
  {
    day: 'Thursday',
    mainLift: 'Recovery',
    status: 'completed',
    sets: [{ label: 'Mobility + light cardio', weightKg: 0, sets: 1, reps: 1, targetRpe: '3' }],
  },
  {
    day: 'Friday',
    mainLift: 'Paused Bench',
    status: 'in-progress',
    sets: [
      { label: 'Top set', weightKg: 92, sets: 3, reps: 3, targetRpe: '8' },
      { label: 'Backoff', weightKg: 80, sets: 3, reps: 5, targetRpe: '7' },
    ],
  },
  {
    day: 'Saturday',
    mainLift: 'Deadlift',
    status: 'planned',
    sets: [
      { label: 'Top set', weightKg: 170, sets: 1, reps: 1, targetRpe: '7' },
      { label: 'Backoff', weightKg: 150, sets: 3, reps: 2, targetRpe: '7' },
    ],
  },
  {
    day: 'Sunday',
    mainLift: 'Rest',
    status: 'planned',
    sets: [],
  },
]
