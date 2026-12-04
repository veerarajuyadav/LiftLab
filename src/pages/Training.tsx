import { TrainingCard } from '../components/TrainingCard'
import { currentTrainingBlock } from '../data/mockAthlete'
import { weeklyTraining } from '../data/mockTraining'

export function Training() {
  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-semibold text-text">Training</h2>
        <p className="mt-1 text-sm text-text-muted">
          Phase {currentTrainingBlock.phaseNumber} &mdash; {currentTrainingBlock.phaseName}, week{' '}
          {currentTrainingBlock.currentWeek} of {currentTrainingBlock.totalWeeks}
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {weeklyTraining.map((day) => (
          <TrainingCard key={day.day} day={day} />
        ))}
      </div>
    </div>
  )
}
