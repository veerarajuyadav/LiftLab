import { Settings as SettingsIcon } from 'lucide-react'
import { athlete, currentTrainingBlock } from '../data/mockAthlete'

export function Topbar({ title }: { title: string }) {
  return (
    <header className="flex h-16 items-center justify-between border-b border-border bg-surface px-6">
      <h1 className="text-base font-semibold text-text">{title}</h1>

      <div className="flex items-center gap-4">
        <div className="hidden items-center gap-2 text-xs text-text-muted sm:flex">
          <span className="rounded-full border border-border px-2.5 py-1">
            Phase {currentTrainingBlock.phaseNumber} &middot; {currentTrainingBlock.phaseName}
          </span>
          <span className="flex items-center gap-1.5 rounded-full border border-border px-2.5 py-1">
            <span className="size-1.5 rounded-full bg-success" />
            {athlete.name} &middot; Active
          </span>
        </div>
        <button
          type="button"
          aria-label="Settings"
          className="flex size-9 items-center justify-center rounded-full border border-border text-text-muted hover:text-text"
        >
          <SettingsIcon size={16} />
        </button>
      </div>
    </header>
  )
}
