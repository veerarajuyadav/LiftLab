import { Gauge, Layers, ListChecks, TrendingUp } from 'lucide-react'
import { Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis, CartesianGrid, Legend } from 'recharts'
import { Badge } from '../components/Badge'
import { ChartCard } from '../components/ChartCard'
import { ProgressBar } from '../components/ProgressBar'
import { SectionCard } from '../components/SectionCard'
import { SessionTable } from '../components/SessionTable'
import { StatCard } from '../components/StatCard'
import { ReadinessCheckIn } from '../components/ReadinessCheckIn'
import { athlete, currentTrainingBlock, readiness } from '../data/mockAthlete'
import { nextSession, recentSessions, strengthSummaries, weeklyStrengthTrend } from '../data/mockOverview'
import { LIFT_LABELS } from '../types/common'

export function Overview() {
  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-semibold text-text">Good afternoon, {athlete.name}</h2>
        <p className="mt-1 text-sm text-text-muted">Here's your current strength and training overview.</p>
      </div>

      <ReadinessCheckIn />

      <SectionCard>
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <p className="text-xs font-semibold tracking-wide text-text-muted uppercase">Current Block</p>
            <p className="mt-1 text-lg font-semibold text-text">
              Phase {currentTrainingBlock.phaseNumber} &mdash; {currentTrainingBlock.phaseName}
            </p>
          </div>
          <Badge variant="accent">
            Week {currentTrainingBlock.currentWeek} / {currentTrainingBlock.totalWeeks}
          </Badge>
        </div>
        <div className="mt-4">
          <ProgressBar value={currentTrainingBlock.currentWeek} max={currentTrainingBlock.totalWeeks} />
        </div>
      </SectionCard>

      <div className="grid gap-4 md:grid-cols-3">
        {strengthSummaries.map((summary) => (
          <StatCard
            key={summary.lift}
            title={LIFT_LABELS[summary.lift]}
            value={summary.estimated1RM.toString()}
            unit="kg"
            secondaryLabel="Best recent single"
            secondaryValue={`${summary.bestRecentSingle} kg`}
            trend={summary.trend}
            trendLabel={summary.trendLabel}
          />
        ))}
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <ChartCard title="Strength trend" subtitle="Estimated 1RM over the current block (demo data)">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={weeklyStrengthTrend} margin={{ top: 4, right: 8, left: -16, bottom: 0 }}>
                <CartesianGrid stroke="#23262e" vertical={false} />
                <XAxis dataKey="week" stroke="#6b7280" fontSize={12} tickLine={false} axisLine={false} />
                <YAxis stroke="#6b7280" fontSize={12} tickLine={false} axisLine={false} unit="kg" />
                <Tooltip
                  contentStyle={{ background: '#181a21', border: '1px solid #23262e', borderRadius: 8, fontSize: 12 }}
                  labelStyle={{ color: '#e8e9ec' }}
                />
                <Legend wrapperStyle={{ fontSize: 12, color: '#9aa0ab' }} />
                <Line type="monotone" dataKey="squat" name="Squat" stroke="#3d8bff" strokeWidth={2} dot={false} />
                <Line type="monotone" dataKey="bench" name="Bench" stroke="#34d399" strokeWidth={2} dot={false} />
                <Line type="monotone" dataKey="deadlift" name="Deadlift" stroke="#fbbf24" strokeWidth={2} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </ChartCard>
        </div>

        <SectionCard title="Training readiness" subtitle="Demo data">
          <div className="space-y-4">
            <div>
              <div className="flex items-center justify-between text-sm">
                <span className="flex items-center gap-1.5 text-text-muted">
                  <Gauge size={14} /> Overall readiness
                </span>
                <span className="font-medium text-text">{readiness.overallReadiness}%</span>
              </div>
              <div className="mt-1.5">
                <ProgressBar value={readiness.overallReadiness} />
              </div>
            </div>
            <div className="flex items-center justify-between text-sm">
              <span className="flex items-center gap-1.5 text-text-muted">
                <TrendingUp size={14} /> Recent RPE
              </span>
              <span className="font-medium text-text">{readiness.recentRpe}</span>
            </div>
            <div className="flex items-center justify-between text-sm">
              <span className="flex items-center gap-1.5 text-text-muted">
                <ListChecks size={14} /> Training consistency
              </span>
              <span className="font-medium text-text">{readiness.trainingConsistencyPercent}%</span>
            </div>
            <div className="flex items-center justify-between text-sm">
              <span className="flex items-center gap-1.5 text-text-muted">
                <Layers size={14} /> Fatigue status
              </span>
              <Badge variant={readiness.fatigueStatus === 'high' ? 'danger' : readiness.fatigueStatus === 'moderate' ? 'warning' : 'success'}>
                {readiness.fatigueStatus}
              </Badge>
            </div>
          </div>
        </SectionCard>
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <SectionCard title="Recent training">
            <SessionTable sessions={recentSessions} />
          </SectionCard>
        </div>

        <SectionCard title="Next Session">
          <p className="text-sm font-medium text-text-muted">Primary {LIFT_LABELS[nextSession.lift]}</p>
          <p className="mt-1 text-2xl font-semibold text-text">
            {nextSession.primary.weightKg} kg &times; {nextSession.primary.reps}
          </p>
          <p className="text-xs text-text-faint">Target exposure</p>

          <div className="mt-4 border-t border-border pt-4">
            <p className="text-xs font-semibold tracking-wide text-text-muted uppercase">Backoff</p>
            <p className="mt-1 text-sm font-medium text-text">
              {nextSession.backoff.weightKg} kg &times; {nextSession.backoff.reps} &times; {nextSession.backoff.sets}
            </p>
          </div>

          <p className="mt-4 rounded-lg bg-surface-2 p-3 text-xs text-text-muted">{nextSession.note}</p>
        </SectionCard>
      </div>
    </div>
  )
}
