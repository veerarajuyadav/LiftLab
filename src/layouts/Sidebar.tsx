import { Activity, BarChart3, Bot, History, LayoutDashboard, Settings, Video } from 'lucide-react'
import { NavLink } from 'react-router-dom'
import { athlete, currentTrainingBlock } from '../data/mockAthlete'
import { cn } from '../lib/utils'

const NAV_ITEMS = [
  { to: '/', label: 'Overview', icon: LayoutDashboard, end: true },
  { to: '/analyze', label: 'Analyze', icon: Video, end: false },
  { to: '/coach', label: 'Coach', icon: Bot, end: false },
  { to: '/training', label: 'Training', icon: Activity, end: false },
  { to: '/progress', label: 'Progress', icon: BarChart3, end: false },
  { to: '/history', label: 'History', icon: History, end: false },
  { to: '/settings', label: 'Settings', icon: Settings, end: false },
]

export function Sidebar() {
  return (
    <aside className="hidden w-64 shrink-0 flex-col border-r border-border bg-surface lg:flex">
      <div className="border-b border-border px-6 py-5">
        <p className="text-lg font-bold tracking-wide text-text">LIFTLAB</p>
        <p className="mt-0.5 text-xs text-text-muted">Powerlifting Intelligence</p>
      </div>

      <nav className="flex-1 space-y-1 px-3 py-4">
        {NAV_ITEMS.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.end}
            className={({ isActive }) =>
              cn(
                'flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors',
                isActive
                  ? 'bg-accent-soft text-accent-strong'
                  : 'text-text-muted hover:bg-surface-2 hover:text-text',
              )
            }
          >
            <item.icon size={18} />
            {item.label}
          </NavLink>
        ))}
      </nav>

      <div className="border-t border-border px-4 py-4">
        <div className="rounded-lg bg-surface-2 p-3">
          <div className="flex items-center gap-2">
            <div className="flex size-9 items-center justify-center rounded-full bg-accent-soft text-sm font-semibold text-accent-strong">
              {athlete.name.charAt(0)}
            </div>
            <div className="min-w-0">
              <p className="truncate text-sm font-medium text-text">{athlete.name}</p>
              <p className="truncate text-xs text-text-faint">{athlete.experienceLevel}</p>
            </div>
          </div>
          <div className="mt-3 flex items-center justify-between text-xs">
            <span className="text-text-muted">
              Phase {currentTrainingBlock.phaseNumber} &middot; Wk {currentTrainingBlock.currentWeek}/
              {currentTrainingBlock.totalWeeks}
            </span>
            <span className="flex items-center gap-1 text-success">
              <span className="size-1.5 rounded-full bg-success" />
              Active
            </span>
          </div>
        </div>
      </div>
    </aside>
  )
}
