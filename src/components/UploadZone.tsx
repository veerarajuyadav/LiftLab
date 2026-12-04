import { UploadCloud, Video } from 'lucide-react'

export function UploadZone({
  onFileSelect,
  disabled = false,
}: {
  onFileSelect: (file: File | null) => void
  disabled?: boolean
}) {
  return (
    <div className="flex flex-col items-center justify-center gap-4 rounded-xl border-2 border-dashed border-border bg-surface-2/40 px-6 py-16 text-center">
      <div className="flex size-14 items-center justify-center rounded-full bg-accent-soft text-accent-strong">
        <UploadCloud size={26} />
      </div>
      <div>
        <p className="text-base font-semibold text-text">Upload a lifting video</p>
        <p className="mt-1 text-sm text-text-muted">Supported formats: MP4 / MOV</p>
      </div>
      <div className="flex flex-wrap items-center justify-center gap-3">
        <label
          className={`cursor-pointer rounded-lg bg-accent px-4 py-2 text-sm font-medium text-white hover:bg-accent-strong ${
            disabled ? 'pointer-events-none opacity-50' : ''
          }`}
        >
          Choose Video
          <input
            type="file"
            accept="video/mp4,video/quicktime,.mp4,.mov"
            className="sr-only"
            disabled={disabled}
            onChange={(event) => onFileSelect(event.target.files?.[0] ?? null)}
          />
        </label>
        <button
          type="button"
          className="flex items-center gap-2 rounded-lg border border-border px-4 py-2 text-sm font-medium text-text-muted hover:border-border-strong hover:text-text"
        >
          <Video size={16} />
          Record Later
        </button>
      </div>
    </div>
  )
}
