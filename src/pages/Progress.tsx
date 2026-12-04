import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { ChartCard } from '../components/ChartCard'
import { SectionCard } from '../components/SectionCard'
import { bestLifts, benchProgress, deadliftProgress, rpeTrend, squatProgress, totalProgress, volumeTrend } from '../data/mockProgress'
import { LIFT_LABELS } from '../types/common'
import type { ProgressSeries } from '../types/progress'

const tooltipStyle = { background: '#181a21', border: '1px solid #23262e', borderRadius: 8, fontSize: 12 }
const axisProps = { stroke: '#6b7280', fontSize: 12, tickLine: false, axisLine: false }

function EstimatedOneRmChart({ series, color }: { series: ProgressSeries; color: string }) {
  return (
    <ResponsiveContainer width="100%" height="100%">
      <LineChart data={series.points} margin={{ top: 4, right: 8, left: -16, bottom: 0 }}>
        <CartesianGrid stroke="#23262e" vertical={false} />
        <XAxis dataKey="week" {...axisProps} />
        <YAxis {...axisProps} unit="kg" />
        <Tooltip contentStyle={tooltipStyle} labelStyle={{ color: '#e8e9ec' }} />
        <Line type="monotone" dataKey="estimated1RM" name="Est. 1RM" stroke={color} strokeWidth={2} dot={false} />
      </LineChart>
    </ResponsiveContainer>
  )
}

export function Progress() {
  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-semibold text-text">Progress</h2>
        <p className="mt-1 text-sm text-text-muted">Estimated strength and training load trends (demo data).</p>
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <ChartCard title="Squat progress" subtitle="Estimated 1RM">
          <EstimatedOneRmChart series={squatProgress} color="#3d8bff" />
        </ChartCard>
        <ChartCard title="Bench progress" subtitle="Estimated 1RM">
          <EstimatedOneRmChart series={benchProgress} color="#34d399" />
        </ChartCard>
        <ChartCard title="Deadlift progress" subtitle="Estimated 1RM">
          <EstimatedOneRmChart series={deadliftProgress} color="#fbbf24" />
        </ChartCard>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <ChartCard title="Total progress" subtitle="Combined estimated 1RM (S+B+D)">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={totalProgress.points} margin={{ top: 4, right: 8, left: -16, bottom: 0 }}>
              <CartesianGrid stroke="#23262e" vertical={false} />
              <XAxis dataKey="week" {...axisProps} />
              <YAxis {...axisProps} unit="kg" />
              <Tooltip contentStyle={tooltipStyle} labelStyle={{ color: '#e8e9ec' }} />
              <Line type="monotone" dataKey="estimated1RM" name="Total" stroke="#5b9eff" strokeWidth={2} dot={false} />
            </LineChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard title="Training volume" subtitle="Weekly tonnage">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={volumeTrend} margin={{ top: 4, right: 8, left: -16, bottom: 0 }}>
              <CartesianGrid stroke="#23262e" vertical={false} />
              <XAxis dataKey="week" {...axisProps} />
              <YAxis {...axisProps} unit="kg" />
              <Tooltip contentStyle={tooltipStyle} labelStyle={{ color: '#e8e9ec' }} />
              <Bar dataKey="volumeKg" name="Volume" fill="#3d8bff" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <ChartCard title="RPE trend" subtitle="Average session RPE">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={rpeTrend} margin={{ top: 4, right: 8, left: -16, bottom: 0 }}>
              <CartesianGrid stroke="#23262e" vertical={false} />
              <XAxis dataKey="week" {...axisProps} />
              <YAxis {...axisProps} domain={[5, 10]} />
              <Tooltip contentStyle={tooltipStyle} labelStyle={{ color: '#e8e9ec' }} />
              <Line type="monotone" dataKey="averageRpe" name="Avg RPE" stroke="#f87171" strokeWidth={2} dot={false} />
            </LineChart>
          </ResponsiveContainer>
        </ChartCard>

        <SectionCard title="Best lifts" subtitle="Current training block">
          <div className="space-y-3">
            {bestLifts.map((lift) => (
              <div key={lift.lift} className="flex items-center justify-between rounded-lg border border-border bg-surface-2/50 px-4 py-3">
                <div>
                  <p className="text-sm font-medium text-text">{LIFT_LABELS[lift.lift]}</p>
                  <p className="text-xs text-text-faint">{lift.date}</p>
                </div>
                <p className="text-lg font-semibold text-text">
                  {lift.weightKg} kg &times; {lift.reps}
                </p>
              </div>
            ))}
          </div>
        </SectionCard>
      </div>
    </div>
  )
}
