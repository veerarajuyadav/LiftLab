export function ProgressBar({ value, max = 100 }: { value: number; max?: number }) {
  const percent = Math.min(100, Math.max(0, (value / max) * 100))
  return (
    <div className="h-2 w-full rounded-full bg-surface-2">
      <div
        className="h-2 rounded-full bg-accent transition-[width]"
        style={{ width: `${percent}%` }}
      />
    </div>
  )
}
