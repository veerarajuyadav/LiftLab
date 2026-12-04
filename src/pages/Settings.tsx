import { Camera, Database, Palette, Ruler, User, Video } from 'lucide-react'
import { SectionCard } from '../components/SectionCard'
import { athlete } from '../data/mockAthlete'

export function Settings() {
  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-semibold text-text">Settings</h2>
        <p className="mt-1 text-sm text-text-muted">Profile, units, and analysis preferences.</p>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <SectionCard
          title="Athlete profile"
          action={
            <div className="flex size-9 items-center justify-center rounded-full bg-accent-soft text-accent-strong">
              <User size={16} />
            </div>
          }
        >
          <div className="space-y-3 text-sm">
            <div className="flex items-center justify-between">
              <span className="text-text-muted">Name</span>
              <span className="font-medium text-text">{athlete.name}</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-text-muted">Weight class</span>
              <span className="font-medium text-text">{athlete.weightClass}</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-text-muted">Bodyweight</span>
              <span className="font-medium text-text">{athlete.bodyweightKg} kg</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-text-muted">Experience level</span>
              <span className="font-medium text-text">{athlete.experienceLevel}</span>
            </div>
          </div>
        </SectionCard>

        <SectionCard
          title="Units"
          action={
            <div className="flex size-9 items-center justify-center rounded-full bg-accent-soft text-accent-strong">
              <Ruler size={16} />
            </div>
          }
        >
          <div className="flex items-center justify-between text-sm">
            <span className="text-text-muted">Weight unit</span>
            <select className="rounded-lg border border-border bg-surface-2 px-3 py-1.5 text-text" defaultValue="kg">
              <option value="kg">Kilograms (kg)</option>
            </select>
          </div>
        </SectionCard>

        <SectionCard
          title="Video analysis settings"
          subtitle="UI only &mdash; analysis engine not yet connected"
          action={
            <div className="flex size-9 items-center justify-center rounded-full bg-accent-soft text-accent-strong">
              <Video size={16} />
            </div>
          }
        >
          <div className="space-y-3 text-sm">
            <div className="flex items-center justify-between">
              <span className="text-text-muted">Default lift</span>
              <select className="rounded-lg border border-border bg-surface-2 px-3 py-1.5 text-text" defaultValue="squat">
                <option value="squat">Squat</option>
                <option value="bench">Bench Press</option>
                <option value="deadlift">Deadlift</option>
              </select>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-text-muted">Auto rep detection</span>
              <span className="text-text-faint">Coming soon</span>
            </div>
          </div>
        </SectionCard>

        <SectionCard
          title="Camera / view settings"
          action={
            <div className="flex size-9 items-center justify-center rounded-full bg-accent-soft text-accent-strong">
              <Camera size={16} />
            </div>
          }
        >
          <div className="space-y-3 text-sm">
            <div className="flex items-center justify-between">
              <span className="text-text-muted">Preferred camera angle</span>
              <select className="rounded-lg border border-border bg-surface-2 px-3 py-1.5 text-text" defaultValue="side">
                <option value="side">Side view</option>
                <option value="front">Front view</option>
                <option value="angled">45&deg; angled</option>
              </select>
            </div>
          </div>
        </SectionCard>

        <SectionCard
          title="Data storage"
          action={
            <div className="flex size-9 items-center justify-center rounded-full bg-accent-soft text-accent-strong">
              <Database size={16} />
            </div>
          }
        >
          <p className="text-sm text-text-muted">
            All data shown in this build is local demo data. No video or performance data is uploaded or stored remotely yet.
          </p>
        </SectionCard>

        <SectionCard
          title="Appearance"
          action={
            <div className="flex size-9 items-center justify-center rounded-full bg-accent-soft text-accent-strong">
              <Palette size={16} />
            </div>
          }
        >
          <div className="flex items-center justify-between text-sm">
            <span className="text-text-muted">Theme</span>
            <span className="font-medium text-text">Dark (default)</span>
          </div>
        </SectionCard>
      </div>
    </div>
  )
}
