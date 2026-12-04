import { useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import { Clock3, FileVideo, Play, Trash2 } from 'lucide-react'
import { Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Badge } from '../components/Badge'
import { SectionCard } from '../components/SectionCard'
import { UploadZone } from '../components/UploadZone'
import { TrainingContextPicker, TrainingContextSummary } from '../components/TrainingContextPicker'
import {
  deleteVideo,
  getVideoBaseline,
  getVideoObservations,
  getVideoRpe,
  getVideoInterpretation,
  getVideoWithinComparisons,
  getVideoCoaching,
  getProfessionalCoaching,
  addUserConfirmedObservation,
  getSessions,
  getVideos,
  queueVideoProcessing,
  updateVideoTrainingContext,
  type ApiBaseline,
  type ApiObservation,
  type ApiRpeResult,
  type ApiInterpretation,
  type ApiWithinVideoResult,
  type ApiCoachingResult,
  type ApiProfessionalCoachingResult,
  uploadVideo,
  updateSet,
  type ApiSession,
  type ApiVideo,
} from '../lib/api'
import { LIFT_LABELS } from '../types/common'
import { analysisMetrics, liftOptions } from '../data/mockAnalyze'
import { cn } from '../lib/utils'
import type { Lift } from '../types/common'

const STATUS_LABELS: Record<string, string> = {
  UPLOADED: 'Uploaded — Analysis pending',
  QUEUED: 'Queued — Analysis pending',
  PROCESSING: 'Processing — Analysis pending',
  COMPLETED: 'Completed',
  FAILED: 'Failed',
}

function validRepCount(result: NonNullable<ApiVideo['analysis_result']>): number {
  return result.reps.filter((rep) => (rep.confidence ?? 0) >= 0.65).length
}

export function Analyze() {
  const [selectedLift, setSelectedLift] = useState<Lift>('squat')
  const [selectedFile, setSelectedFile] = useState<File | null>(null)
  const [durationSeconds, setDurationSeconds] = useState<number | null>(null)
  const [selectedSessionId, setSelectedSessionId] = useState('')
  const [selectedSetId, setSelectedSetId] = useState('')
  const [sessions, setSessions] = useState<ApiSession[]>([])
  const [videos, setVideos] = useState<ApiVideo[]>([])
  const [baseline, setBaseline] = useState<ApiBaseline | null>(null)
  const [observations, setObservations] = useState<Record<number, ApiObservation[]>>({})
  const [rpeResults, setRpeResults] = useState<Record<number, ApiRpeResult>>({})
  const [interpretations, setInterpretations] = useState<Record<number, ApiInterpretation>>({})
  const [withinVideoComparisons, setWithinVideoComparisons] = useState<Record<number, ApiWithinVideoResult>>({})
  const [coachingResults, setCoachingResults] = useState<Record<number, ApiCoachingResult>>({})
  const [professionalCoachingResults, setProfessionalCoachingResults] = useState<Record<number, ApiProfessionalCoachingResult>>({})
  const [isLoading, setIsLoading] = useState(true)
  const [isUploading, setIsUploading] = useState(false)
  const [editingVideoId, setEditingVideoId] = useState<number | null>(null)
  const [expandedAnalysisIds, setExpandedAnalysisIds] = useState<number[]>([])
  const [message, setMessage] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  function toggleAnalysis(videoId: number) {
    setExpandedAnalysisIds((current) =>
      current.includes(videoId) ? current.filter((id) => id !== videoId) : [...current, videoId],
    )
  }

  function expandAllAnalyses() {
    setExpandedAnalysisIds(
      videos
        .filter((video) => video.analysis_result?.analysis_status === 'COMPLETED')
        .map((video) => video.id),
    )
  }

  function collapseAllAnalyses() {
    setExpandedAnalysisIds([])
  }

  function handleAnalysisSessionChange(value: string) {
    setSelectedSessionId(value)
    setSelectedSetId('')
    setExpandedAnalysisIds([])
    setBaseline(null)
  }

  function handleAnalysisSetChange(value: string) {
    setSelectedSetId(value)
    setExpandedAnalysisIds([])
    setBaseline(null)
  }

  useEffect(() => {
    Promise.all([getSessions(), getVideos()])
      .then(async ([loadedSessions, loadedVideos]) => {
        setSessions(loadedSessions)
        setVideos(loadedVideos)
        const completedObservations = await Promise.all(
          loadedVideos
            .filter((video) => video.analysis_result?.analysis_status === 'COMPLETED')
            .map(async (video) => [video.id, (await getVideoObservations(video.id)).observations] as const),
        )
        setObservations(Object.fromEntries(completedObservations))
        const completedRpe = await Promise.all(
          loadedVideos
            .filter((video) => video.analysis_result?.analysis_status === 'COMPLETED')
            .map(async (video) => [video.id, await getVideoRpe(video.id)] as const),
        )
        setRpeResults(Object.fromEntries(completedRpe))
        const completedInterpretations = await Promise.all(
          loadedVideos
            .filter((video) => video.analysis_result?.analysis_status === 'COMPLETED')
            .map(async (video) => [video.id, await getVideoInterpretation(video.id)] as const),
        )
        setInterpretations(Object.fromEntries(completedInterpretations))
        const completedComparisons = await Promise.all(
          loadedVideos
            .filter((video) => video.analysis_result?.analysis_status === 'COMPLETED')
            .map(async (video) => [video.id, await getVideoWithinComparisons(video.id)] as const),
        )
        setWithinVideoComparisons(Object.fromEntries(completedComparisons))
        const completedCoaching = await Promise.all(
          loadedVideos
            .filter((video) => video.analysis_result?.analysis_status === 'COMPLETED')
            .map(async (video) => [video.id, await getVideoCoaching(video.id)] as const),
        )
        setCoachingResults(Object.fromEntries(completedCoaching))
        const completedProfessionalCoaching = await Promise.all(
          loadedVideos
            .filter((video) => video.analysis_result?.analysis_status === 'COMPLETED')
            .map(async (video) => [video.id, await getProfessionalCoaching(video.id)] as const),
        )
        setProfessionalCoachingResults(Object.fromEntries(completedProfessionalCoaching))
        const latestCompleted = loadedVideos.find(
          (video) => video.analysis_result?.analysis_status === 'COMPLETED',
        )
        if (latestCompleted) setExpandedAnalysisIds([latestCompleted.id])
      })
      .catch((requestError: unknown) => {
        setError(requestError instanceof Error ? requestError.message : 'Unable to load local video data.')
      })
      .finally(() => setIsLoading(false))
  }, [])

  const previewUrl = useMemo(
    () => (selectedFile ? URL.createObjectURL(selectedFile) : null),
    [selectedFile],
  )

  useEffect(() => {
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl)
    }
  }, [previewUrl])

  const latestCompletedVideo = videos.find(
    (video) => video.analysis_result?.analysis_status === 'COMPLETED',
  )
  const previewVideo = videos.find(
    (video) => video.analysis_result?.analysis_status === 'COMPLETED'
      && video.analysis_result.quality_status === 'RELIABLE',
  ) ?? latestCompletedVideo
  const explicitContextSelected = selectedSessionId !== ''
  const selectedSetVideos = selectedSetId
    ? videos.filter((video) =>
        video.training_session_id === Number(selectedSessionId)
        && video.set_id === Number(selectedSetId),
      )
    : []
  const selectedReportVideo = explicitContextSelected
    ? selectedSetVideos[0] ?? null
    : previewVideo ?? null
  const reportVideos = explicitContextSelected
    ? selectedReportVideo ? [selectedReportVideo] : []
    : videos
  const latestAnalysis = selectedReportVideo?.analysis_result ?? null
  const displayedBaseline = selectedReportVideo?.analysis_result?.analysis_status === 'COMPLETED'
    ? baseline
    : null
  const analysisPreviewStatus = explicitContextSelected
    ? selectedSetId
      ? selectedReportVideo?.analysis_result?.analysis_status === 'COMPLETED'
        ? 'Analysis complete'
        : selectedReportVideo
          ? 'Analysis pending'
          : 'No video analysis'
      : 'Select a set'
    : videos.some((video) => video.analysis_result?.analysis_status === 'FAILED')
      ? 'Analysis failed'
      : latestAnalysis
        ? 'Analysis complete'
        : 'Analysis pending'
  useEffect(() => {
    if (!selectedReportVideo?.analysis_result
      || selectedReportVideo.analysis_result.analysis_status !== 'COMPLETED') {
      return
    }
    let active = true
    getVideoBaseline(selectedReportVideo.id)
      .then((loadedBaseline) => {
        if (active) setBaseline(loadedBaseline)
      })
      .catch((requestError: unknown) => {
        if (active) {
          setError(requestError instanceof Error ? requestError.message : 'Unable to load baseline.')
        }
      })
    return () => {
      active = false
    }
  }, [selectedReportVideo?.id, selectedReportVideo?.analysis_result])
  const sessionLabels = useMemo(
    () => new Map(sessions.map((session) => [session.id, `Week ${session.week_number} — ${session.day}`])),
    [sessions],
  )

  function handleFileSelect(file: File | null) {
    setMessage(null)
    setError(null)
    if (!file) return
    if (!['video/mp4', 'video/quicktime'].includes(file.type)) {
      setError('Only MP4 and MOV video files are supported.')
      return
    }

    setDurationSeconds(null)
    setSelectedFile(file)
  }

  function handleLiftChange(lift: Lift) {
    setSelectedLift(lift)
    setSelectedSessionId('')
    setSelectedSetId('')
  }

  async function handleUpload() {
    if (!selectedFile) {
      setError('Choose a video before uploading.')
      return
    }
    setIsUploading(true)
    setError(null)
    setMessage(null)
    try {
      const video = await uploadVideo(
        selectedFile,
        selectedLift,
        selectedSessionId ? Number(selectedSessionId) : undefined,
        selectedSetId ? Number(selectedSetId) : undefined,
        durationSeconds,
      )
      setVideos((current) => [video, ...current])
      if (video.analysis_result?.analysis_status === 'COMPLETED') {
        setExpandedAnalysisIds((current) => [...current, video.id])
      }
      setMessage('Video uploaded locally. Analysis is pending; no biomechanics were calculated.')
      setSelectedFile(null)
    } catch (requestError: unknown) {
      console.error('LiftLab video upload failed', requestError)
      setError(requestError instanceof Error ? requestError.message : 'Unable to upload video.')
    } finally {
      setIsUploading(false)
    }

  }

  async function handleContextSave(videoId: number, sessionId: string, setId: string) {
    setError(null)
    try {
      const updated = await updateVideoTrainingContext(
        videoId,
        sessionId ? Number(sessionId) : null,
        setId ? Number(setId) : null,
      )
      setVideos((current) => current.map((video) => (video.id === videoId ? updated : video)))
      setEditingVideoId(null)
      setMessage('Training context saved.')
      if (updated.analysis_result?.analysis_status === 'COMPLETED') {
        setBaseline(await getVideoBaseline(updated.id))
      }
    } catch (requestError: unknown) {
      console.error('LiftLab training context update failed', requestError)
      setError(requestError instanceof Error ? requestError.message : 'Unable to save training context.')
    }
  }

  async function handleQueue(videoId: number) {
    setError(null)
    setMessage('Analysis queued')
    await new Promise((resolve) => window.setTimeout(resolve, 0))
    setMessage('Processing video...')
    try {
      const queued = await queueVideoProcessing(videoId)
      setVideos((current) => current.map((video) => (video.id === videoId ? queued : video)))
      if (queued.analysis_result?.analysis_status === 'COMPLETED') {
        setExpandedAnalysisIds((current) => [...new Set([...current, videoId])])
        const generatedObservations = await getVideoObservations(videoId)
        const generatedRpe = await getVideoRpe(videoId)
        const generatedInterpretation = await getVideoInterpretation(videoId)
        const generatedComparisons = await getVideoWithinComparisons(videoId)
        setObservations((current) => ({
          ...current,
          [videoId]: generatedObservations.observations,
        }))
        setRpeResults((current) => ({ ...current, [videoId]: generatedRpe }))
        setInterpretations((current) => ({ ...current, [videoId]: generatedInterpretation }))
        setWithinVideoComparisons((current) => ({ ...current, [videoId]: generatedComparisons }))
        const generatedCoaching = await getVideoCoaching(videoId)
        setCoachingResults((current) => ({ ...current, [videoId]: generatedCoaching }))
      }
      if (queued.analysis_result?.analysis_status === 'COMPLETED') {
        setBaseline(await getVideoBaseline(videoId))
        setMessage('Analysis complete.')
      } else if (queued.analysis_result?.analysis_status === 'FAILED') {
        setMessage(null)
        setError(queued.analysis_result.error_message ?? 'Analysis failed.')
      } else {
        setMessage('Analysis queued.')
      }
    } catch (requestError: unknown) {
      console.error('LiftLab video processing request failed', requestError)
      setMessage(null)
      setError(requestError instanceof Error ? requestError.message : 'Unable to queue video.')
    }
  }

  async function handleDelete(videoId: number) {
    try {
      await deleteVideo(videoId)
      setVideos((current) => current.filter((video) => video.id !== videoId))
    } catch (requestError: unknown) {
      console.error('LiftLab video deletion failed', requestError)
      setError(requestError instanceof Error ? requestError.message : 'Unable to delete video.')
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-semibold text-text">Analyze</h2>
        <p className="mt-1 text-sm text-text-muted">Upload a video for local squat movement measurement.</p>
        <p className="mt-2 text-xs text-text-faint">Best results: side-view squat video with full body visible.</p>
      </div>

      {error && <p className="rounded-lg border border-danger/30 bg-danger/10 p-4 text-sm text-danger">{error}</p>}
      {message && <p className="rounded-lg border border-success/30 bg-success/10 p-4 text-sm text-success">{message}</p>}

      <SectionCard title="Lift">
        <div className="flex flex-wrap gap-2">
          {liftOptions.map((option) => (
            <button
              key={option.value}
              type="button"
              onClick={() => handleLiftChange(option.value)}
              className={cn(
                'rounded-lg border px-4 py-2 text-sm font-medium transition-colors',
                selectedLift === option.value
                  ? 'border-accent/50 bg-accent-soft text-accent-strong'
                  : 'border-border text-text-muted hover:text-text',
              )}
            >
              {option.label}
            </button>
          ))}
        </div>
      </SectionCard>

      <SectionCard
        title="Analysis context"
        subtitle="Select a training set to view only its attached video analysis"
      >
        <TrainingContextPicker
          lift={selectedLift}
          sessions={sessions}
          sessionId={selectedSessionId}
          setId={selectedSetId}
          onSessionChange={handleAnalysisSessionChange}
          onSetChange={handleAnalysisSetChange}
        />
      </SectionCard>

      <SectionCard title="Upload a lifting video" subtitle="Local storage only — MP4 / MOV">
        <UploadZone onFileSelect={handleFileSelect} disabled={isUploading} />
        {selectedFile && (
          <div className="mt-4 grid gap-4 lg:grid-cols-2">
            <div className="overflow-hidden rounded-lg border border-border bg-black">
              {previewUrl && (
                <video
                  className="aspect-video w-full object-contain"
                  src={previewUrl}
                  controls
                  onLoadedMetadata={(event) => setDurationSeconds(event.currentTarget.duration)}
                />
              )}
            </div>
            <div className="space-y-4 rounded-lg border border-border bg-surface-2/50 p-4">
              <div className="flex items-start gap-3">
                <FileVideo size={18} className="mt-0.5 text-accent-strong" />
                <div>
                  <p className="break-all text-sm font-medium text-text">{selectedFile.name}</p>
                  <p className="mt-1 text-xs text-text-muted">
                    {formatBytes(selectedFile.size)} · {durationSeconds == null ? 'Duration loading' : formatDuration(durationSeconds)}
                  </p>
                </div>
              </div>
              <button
                type="button"
                onClick={handleUpload}
                disabled={isUploading || isLoading}
                className="w-full rounded-lg bg-accent px-4 py-2 text-sm font-medium text-white hover:bg-accent-strong disabled:cursor-not-allowed disabled:opacity-50"
              >
                {isUploading ? 'Uploading locally...' : 'Upload Video'}
              </button>
            </div>
          </div>
        )}
      </SectionCard>

      <SectionCard
        title="Video history"
        subtitle="Stored locally; analysis has not been run"
        action={
          <div className="flex gap-2">
            <button type="button" onClick={expandAllAnalyses} className="text-xs text-text-muted hover:text-text">
              Expand all
            </button>
            <button type="button" onClick={collapseAllAnalyses} className="text-xs text-text-muted hover:text-text">
              Collapse all
            </button>
          </div>
        }
      >
        {isLoading ? (
          <p className="text-sm text-text-muted">Loading local videos...</p>
        ) : explicitContextSelected && !selectedSetId ? (
          <p className="text-sm text-text-faint">Select a specific set to view its attached analysis.</p>
        ) : explicitContextSelected && !selectedReportVideo ? (
          <p className="text-sm text-text-faint">No video analysis available for this set.</p>
        ) : videos.length === 0 ? (
          <p className="text-sm text-text-faint">No videos uploaded yet.</p>
        ) : (
          <div className="space-y-3">
            {reportVideos.map((video) => (
              <div key={video.id} className="flex flex-col gap-3 rounded-lg border border-border bg-surface-2/40 p-4">
                <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                  <div className="flex min-w-0 items-start gap-3">
                    <Play size={17} className="mt-0.5 shrink-0 text-accent-strong" />
                    <div className="min-w-0">
                      <p className="truncate text-sm font-medium text-text">{video.original_filename ?? video.stored_filename}</p>
                      <p className="mt-1 text-xs text-text-muted">
                        {video.lift_type ? LIFT_LABELS[video.lift_type] : 'Lift not specified'} ·{' '}
                        {video.training_session_id
                          ? sessionLabels.get(video.training_session_id) ?? 'Session unavailable'
                          : 'Training context not assigned'}
                      </p>
                      {getVideoContext(video, sessions) ? (
                        <div className="mt-2">
                          <TrainingContextSummary
                            session={getVideoContext(video, sessions)!.session}
                            selectedSet={getVideoContext(video, sessions)!.selectedSet}
                          />
                        </div>
                      ) : null}
                      <p className="mt-1 flex items-center gap-1 text-xs text-text-faint">
                        <Clock3 size={12} /> {STATUS_LABELS[video.processing_status] ?? video.processing_status}
                      </p>
                    </div>
                  </div>
                  <div className="flex shrink-0 gap-2">
                    {video.processing_status === 'UPLOADED' && (
                      <button
                        type="button"
                        onClick={() => handleQueue(video.id)}
                        className="rounded-lg border border-border px-3 py-1.5 text-xs font-medium text-text-muted hover:border-border-strong hover:text-text"
                      >
                        Analyze
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => setEditingVideoId(editingVideoId === video.id ? null : video.id)}
                      className="rounded-lg border border-border px-3 py-1.5 text-xs font-medium text-text-muted hover:border-border-strong hover:text-text"
                    >
                      {video.training_session_id ? 'Edit context' : 'Assign context'}
                    </button>
                    <button
                      type="button"
                      onClick={() => handleDelete(video.id)}
                      aria-label={`Delete ${video.original_filename ?? 'video'}`}
                      className="flex size-8 items-center justify-center rounded-lg border border-border text-text-muted hover:border-danger/40 hover:text-danger"
                    >
                      <Trash2 size={15} />
                    </button>
                  </div>
                </div>
                {editingVideoId === video.id && (
                  <VideoContextEditor
                    video={video}
                    sessions={sessions}
                    onCancel={() => setEditingVideoId(null)}
                    onSave={(sessionId, setId) => handleContextSave(video.id, sessionId, setId)}
                  />
                )}
                {video.analysis_result?.analysis_status === 'COMPLETED' && (
                  <AnalysisDisclosure
                    video={video}
                    expanded={expandedAnalysisIds.includes(video.id)}
                    current={video.id === selectedReportVideo?.id}
                    context={getVideoContext(video, sessions)}
                    onToggle={() => toggleAnalysis(video.id)}
                  >
                    <AnalysisSummary
                      result={video.analysis_result}
                      baseline={video.id === selectedReportVideo?.id ? displayedBaseline : null}
                      context={getVideoContext(video, sessions)}
                      observations={observations[video.id] ?? []}
                      rpe={rpeResults[video.id]}
                      interpretation={interpretations[video.id]}
                      withinVideo={withinVideoComparisons[video.id]}
                      coaching={coachingResults[video.id]}
                      professionalCoaching={professionalCoachingResults[video.id]}
                      onUserObservation={async (category, repNumber, note) => {
                        await addUserConfirmedObservation(video.id, category, repNumber, note)
                        const updatedCoaching = await getVideoCoaching(video.id)
                        setCoachingResults((current) => ({
                          ...current,
                          [video.id]: updatedCoaching,
                        }))
                      }}
                    />
                  </AnalysisDisclosure>
                )}
                {video.analysis_result?.analysis_status === 'FAILED' && (
                  <p className="text-sm text-danger">
                    {video.analysis_result.error_message ?? 'Analysis failed.'}
                  </p>
                )}
              </div>
            ))}
          </div>
        )}
      </SectionCard>

      <SectionCard
        title={`Analysis preview${selectedReportVideo ? ` · ${selectedReportVideo.original_filename ?? selectedReportVideo.stored_filename}` : ''}`}
        subtitle="Local squat measurements only — no technique interpretation"
        action={<Badge variant={analysisPreviewStatus === 'Analysis failed' ? 'danger' : 'accent'}>{analysisPreviewStatus}</Badge>}
      >
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {analysisMetrics.map((metric) => (
            <div key={metric.label} className="rounded-lg border border-border bg-surface-2/50 p-4">
              <p className="text-sm font-semibold text-text">{metric.label}</p>
              <p className="mt-1 text-xs text-text-faint">{metric.description}</p>
              <p className="mt-3 text-lg font-semibold text-text">
                {formatPreviewMetric(metric.label, latestAnalysis)}
              </p>
            </div>
          ))}
        </div>
        {explicitContextSelected && selectedSetVideos.length > 1 && (
          <p className="mt-3 text-xs text-text-faint">
            Multiple videos are attached to this set; showing the most recently uploaded video.
          </p>
        )}
        {explicitContextSelected && !selectedReportVideo && (
          <p className="mt-3 text-sm text-text-faint">No video analysis available for this set.</p>
        )}
      </SectionCard>
    </div>
  )
}

function VideoContextEditor({
  video,
  sessions,
  onCancel,
  onSave,
}: {
  video: ApiVideo
  sessions: ApiSession[]
  onCancel: () => void
  onSave: (sessionId: string, setId: string) => void
}) {
  const [sessionId, setSessionId] = useState(video.training_session_id?.toString() ?? '')
  const [setId, setSetId] = useState(video.set_id?.toString() ?? '')
  const lift = video.lift_type ?? 'squat'

  return (
    <div className="rounded-lg border border-border bg-surface-2/30 p-4">
      <TrainingContextPicker
        lift={lift}
        sessions={sessions}
        sessionId={sessionId}
        setId={setId}
        onSessionChange={(value) => {
          setSessionId(value)
          setSetId('')
        }}
        onSetChange={setSetId}
      />
      <div className="mt-3 flex justify-end gap-2">
        <button
          type="button"
          onClick={onCancel}
          className="rounded-lg border border-border px-3 py-1.5 text-xs text-text-muted hover:text-text"
        >
          Cancel
        </button>
        <button
          type="button"
          onClick={() => onSave(sessionId, setId)}
          className="rounded-lg bg-accent px-3 py-1.5 text-xs font-medium text-white hover:bg-accent-strong"
        >
          Save context
        </button>
      </div>
    </div>
  )
}

function AnalysisDisclosure({
  video,
  expanded,
  current,
  context,
  onToggle,
  children,
}: {
  video: ApiVideo
  expanded: boolean
  current: boolean
  context: ReturnType<typeof getVideoContext>
  onToggle: () => void
  children: ReactNode
}) {
  const result = video.analysis_result
  if (!result) return null
  const panelId = `analysis-report-${video.id}`
  return (
    <div className="mt-3 border-t border-border pt-3">
      <button
        type="button"
        aria-expanded={expanded}
        aria-controls={panelId}
        onClick={onToggle}
        className="flex w-full items-start gap-3 text-left"
      >
        <span className="mt-0.5 text-xs text-accent-strong" aria-hidden="true">{expanded ? '▼' : '▶'}</span>
        <span className="min-w-0 flex-1">
          <span className="block text-sm font-medium text-text">
            {current ? 'Current analysis · ' : ''}{video.original_filename ?? video.stored_filename}
          </span>
          <span className="mt-1 block text-xs text-text-muted">
            {context ? `Squat · Week ${context.session.week_number} · ${context.session.day}` : 'Training context not assigned'}
          </span>
          <span className="mt-1 block text-xs text-text-faint">
            {result.quality_status ?? 'Quality unavailable'} · {validRepCount(result)} valid reps ·{' '}
            {formatPercent(result.measurement_confidence)} measurement confidence
          </span>
        </span>
      </button>
      {expanded && (
        <div id={panelId} role="region" aria-label={`${video.original_filename ?? 'Video'} analysis report`}>
          {children}
        </div>
      )}
    </div>
  )
}

function getVideoContext(video: ApiVideo, sessions: ApiSession[]) {
  if (video.training_session_id == null) return null
  const session = sessions.find((item) => item.id === video.training_session_id)
  if (!session) return null
  return {
    session,
    selectedSet: session.sets.find((item) => item.id === video.set_id) ?? null,
  }
}

function AnalysisSummary({
  result,
  baseline,
  context,
  observations,
  rpe,
  interpretation,
  withinVideo,
  coaching,
  professionalCoaching,
  onUserObservation,
}: {
  result: NonNullable<ApiVideo['analysis_result']>
  baseline: ApiBaseline | null
  context: ReturnType<typeof getVideoContext>
  observations: ApiObservation[]
  rpe?: ApiRpeResult
  interpretation?: ApiInterpretation
  withinVideo?: ApiWithinVideoResult
  coaching?: ApiCoachingResult
  professionalCoaching?: ApiProfessionalCoachingResult
  onUserObservation?: (category: string, repNumber: number | null, note: string) => Promise<void>
}) {
  const [selectedRepNumber, setSelectedRepNumber] = useState(result.reps[0]?.rep_number ?? 1)
  const hipTrajectory = parseTrajectory(result.hip_trajectory_json, 'hip_y')
  const fps = result.video_fps ?? 0
  const selectedRep = result.reps.find((rep) => rep.rep_number === selectedRepNumber) ?? result.reps[0]
  const selectedHipTrajectory = parseRepTrajectory(selectedRep?.hip_trajectory_json, 'y')
  const selectedKneeTrajectory = parseRepTrajectory(selectedRep?.knee_trajectory_json, 'y')
  const selectedTorsoTrajectory = parseRepTrajectory(selectedRep?.torso_angle_trajectory_json, 'angle')

  return (
    <div className="mt-3 border-t border-border pt-3">
      <h4 className="text-sm font-semibold text-text">Training Context</h4>
      <div className="mt-2">
        {context ? (
          <TrainingContextSummary session={context.session} selectedSet={context.selectedSet} />
        ) : (
          <p className="text-xs text-text-faint">Training context not assigned.</p>
        )}
      </div>
      <h4 className="text-sm font-semibold text-text">Analysis Quality</h4>
      <div className="mt-3 grid gap-3 text-xs text-text-muted sm:grid-cols-4">
        <Metric label="Pose visibility" value={formatPercent(result.pose_detection_percentage)} />
        <Metric label="Rep detection confidence" value={formatPercent(result.rep_detection_confidence)} />
        <Metric label="Measurement confidence" value={formatPercent(result.measurement_confidence)} />
        <Metric label="Quality status" value={result.quality_status ?? 'Unavailable'} />
        <Metric label="Bilateral visibility" value={formatPercent(result.bilateral_landmark_percentage)} />
        <Metric label="Camera view" value={result.view_type ?? 'UNKNOWN'} />
        <Metric label="View confidence" value={formatPercent(result.view_confidence)} />
        <Metric label="Valid reps analyzed" value={validRepCount(result)} />
        <Metric label="Duration" value={result.video_duration_seconds == null ? 'Unavailable' : formatDuration(result.video_duration_seconds)} />
        <Metric
          label="Video"
          value={result.video_width && result.video_height && result.video_fps
            ? `${result.video_width}×${result.video_height} · ${result.video_fps.toFixed(1)} FPS`
            : 'Unavailable'}
        />
      </div>
      <p className="mt-3 text-xs text-text-faint">
        Quality describes measurement reliability, not technique quality. Camera view is classified only when pose evidence supports it.
      </p>
      <div className="mt-2 rounded-lg border border-border/70 bg-surface-2/30 p-3 text-xs text-text-muted">
        <p className="font-medium text-text">Measurement reliability</p>
        <p className="mt-1">
          Primary limitation: {result.view_type === 'UNKNOWN'
            ? 'camera orientation remains uncertain.'
            : 'no camera-view limitation was identified.'}
        </p>
        {result.view_evidence && <p className="mt-1">{result.view_evidence}</p>}
        <p className="mt-1">
          Evidence: pose {formatPercent(result.pose_detection_percentage)}, bilateral {formatPercent(result.bilateral_landmark_percentage)},
          rep confidence {formatPercent(result.rep_detection_confidence)}, {result.total_reps ?? 0} reps.
        </p>
      </div>
      <MovementObservations observations={observations} />
      <WithinVideoComparisonPanel comparison={withinVideo} />
      <CoachingPanel coaching={coaching} onUserObservation={onUserObservation} />
      <ProfessionalCoachingPanel professionalCoaching={professionalCoaching} />
      <RpeAnalysis
        rpe={rpe}
        context={context}
        onReportedRpeSave={async (setId, minimum, maximum) => {
          await updateSet(setId, { actual_rpe_min: minimum, actual_rpe_max: maximum })
        }}
      />
      <PersonalInterpretation interpretation={interpretation} />
      <PersonalBaseline baseline={baseline} />
      <div className="mt-3 grid gap-3 text-xs text-text-muted sm:grid-cols-4">
        <Metric label="Frames" value={result.video_frame_count ?? 'Unavailable'} />
        <Metric label="Processed" value={result.processed_frame_count ?? 'Unavailable'} />
        <Metric label="Valid pose frames" value={result.valid_pose_frame_count ?? 'Unavailable'} />
        <Metric label="Processing time" value={result.processing_time_seconds == null ? 'Unavailable' : `${result.processing_time_seconds.toFixed(2)}s`} />
      </div>
      {result.reps.length > 0 && (
        <div className="mt-3 overflow-x-auto">
          <table className="w-full min-w-[760px] text-left text-xs">
            <thead className="text-text-faint">
              <tr>
                <th className="pb-2 font-medium">Rep</th>
                <th className="pb-2 font-medium">Start frame</th>
                <th className="pb-2 font-medium">Bottom frame</th>
                <th className="pb-2 font-medium">End frame</th>
                <th className="pb-2 font-medium">Duration</th>
                <th className="pb-2 font-medium">Depth metric</th>
                <th className="pb-2 font-medium">Torso angle</th>
                <th className="pb-2 font-medium">Descent</th>
                <th className="pb-2 font-medium">Ascent</th>
                <th className="pb-2 font-medium">Confidence</th>
              </tr>
            </thead>
            <tbody className="text-text-muted">
              {fps > 0 && result.reps.map((rep) => (
                <tr key={rep.id} className="border-t border-border/60">
                  <td className="py-2 text-text">Rep {rep.rep_number}</td>
                  <td className="py-2">{rep.start_frame}</td>
                  <td className="py-2">{rep.bottom_frame}</td>
                  <td className="py-2">{rep.end_frame}</td>
                  <td className="py-2">{formatMetric(rep.duration_seconds, 's')}</td>
                  <td className="py-2">{formatMetric(rep.hip_knee_vertical_offset, ' normalized')}</td>
                  <td className="py-2">{formatMetric(rep.torso_angle_bottom, '°')}</td>
                  <td className="py-2">{formatMetric(rep.descent_duration_seconds, 's')}</td>
                  <td className="py-2">{formatMetric(rep.ascent_duration_seconds, 's')}</td>
                  <td className="py-2">{formatPercent(rep.confidence)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {selectedRep && (
        <>
          <div className="mt-4 flex flex-wrap items-center gap-3">
            <label className="text-xs text-text-muted">
              Selected rep
              <select
                value={selectedRep.rep_number}
                onChange={(event) => setSelectedRepNumber(Number(event.target.value))}
                className="ml-2 rounded-lg border border-border bg-surface px-2 py-1 text-xs text-text"
              >
                {result.reps.map((rep) => (
                  <option key={rep.rep_number} value={rep.rep_number}>
                    Rep {rep.rep_number}
                  </option>
                ))}
              </select>
            </label>
            <div className="flex min-w-[260px] flex-1 items-center gap-1 text-[10px] text-text-faint">
              <span className="text-text-muted">Descent</span>
              <span className="h-2 rounded-l bg-accent/50" style={{ flex: selectedRep.descent_duration_seconds ?? 0 }} />
              <span className="h-2 bg-warning" style={{ flex: 0.08 }} />
              <span className="h-2 rounded-r bg-success/60" style={{ flex: selectedRep.ascent_duration_seconds ?? 0 }} />
              <span className="text-text-muted">Ascent</span>
            </div>
          </div>
          <div className="mt-3 grid gap-3 text-xs text-text-muted sm:grid-cols-3">
            <Metric label={`Selected Rep ${selectedRep.rep_number} bottom knee angle`} value={formatMetric(selectedRep.knee_angle_bottom, '°')} />
            <Metric label={`Selected Rep ${selectedRep.rep_number} bottom torso angle`} value={formatMetric(selectedRep.torso_angle_bottom, '°')} />
            <Metric label={`Selected Rep ${selectedRep.rep_number} duration`} value={formatMetric(selectedRep.duration_seconds, 's')} />
          </div>
          <div className="mt-3 grid gap-3 lg:grid-cols-3">
            <TrajectoryChart
              title="Normalized hip vertical trajectory"
              data={selectedHipTrajectory}
              color="#d89a4a"
              reversed
            />
            <TrajectoryChart
              title="Normalized knee vertical trajectory"
              data={selectedKneeTrajectory}
              color="#6fb1d8"
              reversed
            />
            <TrajectoryChart
              title="Torso inclination through rep"
              data={selectedTorsoTrajectory}
              color="#a98bd4"
            />
          </div>
          <RepComparison reps={result.reps} />
        </>
      )}
      {hipTrajectory.length > 1 && (
        <div className="mt-4">
          <p className="mb-2 text-xs font-medium text-text-muted">Hip vertical position vs time</p>
          <div className="h-52">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={hipTrajectory}>
                <XAxis dataKey="time" tick={{ fontSize: 10 }} stroke="#667085" />
                <YAxis reversed domain={['auto', 'auto']} tick={{ fontSize: 10 }} stroke="#667085" />
                <Tooltip formatter={(value) => typeof value === 'number' ? value.toFixed(3) : value} />
                {result.reps.map((rep) => (
                  <ReferenceLine
                    key={`bottom-${rep.id}`}
                    x={rep.bottom_frame / fps}
                    stroke="#d89a4a"
                    strokeDasharray="3 3"
                    label={{ value: `R${rep.rep_number} bottom`, fontSize: 9, fill: '#d89a4a' }}
                  />
                ))}
                <Line type="monotone" dataKey="value" stroke="#d89a4a" dot={false} strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}
    </div>
  )
}

function MovementObservations({ observations }: { observations: ApiObservation[] }) {
  return (
    <div className="mt-5 border-t border-border pt-4">
      <h4 className="text-sm font-semibold text-text">Movement Observations</h4>
      {observations.length === 0 ? (
        <p className="mt-2 text-xs text-text-faint">No reliable movement conclusion was generated from this video.</p>
      ) : (
        <div className="mt-3 space-y-2">
          {observations.map((observation, index) => (
            <details key={`${observation.category}-${observation.metric}-${index}`} className="rounded-lg border border-border bg-surface-2/40 p-3">
              <summary className="cursor-pointer text-xs font-medium text-text">
                <span className="mr-2 text-accent-strong">●</span>
                {observation.category} · {observation.message}
              </summary>
              <div className="mt-2 space-y-1 pl-4 text-xs text-text-muted">
                <p>Observed value: {formatObservationValue(observation.observed_value, observation.deviation_unit)}</p>
                <p>Confidence: {formatPercent(observation.confidence)}</p>
                <p>{observation.evidence}</p>
              </div>
            </details>
          ))}
        </div>
      )}
    </div>
  )
}

function WithinVideoComparisonPanel({ comparison }: { comparison?: ApiWithinVideoResult }) {
  if (!comparison) return null
  return (
    <div className="mt-5 border-t border-border pt-4">
      <h4 className="text-sm font-semibold text-text">Within-Video Rep Comparison</h4>
      <p className="mt-1 text-xs text-text-faint">
        Adjacent valid repetitions · {comparison.comparison_version}
      </p>
      {comparison.comparisons.length === 0 ? (
        <p className="mt-2 text-xs text-text-faint">{comparison.summary}</p>
      ) : (
        <div className="mt-3 space-y-2">
          {comparison.comparisons.map((item) => (
            <details key={item.id} className="rounded-lg border border-border bg-surface-2/40 p-3">
              <summary className="cursor-pointer text-xs font-medium text-text">
                Rep {item.rep_a} → Rep {item.rep_b} · {item.category} · {item.metric}
              </summary>
              <div className="mt-2 space-y-1 text-xs text-text-muted">
                <p>{formatMetric(item.value_a, item.difference_unit)} → {formatMetric(item.value_b, item.difference_unit)}</p>
                <p>Difference: {formatSignedMetric(item.difference, item.difference_unit)}</p>
                <p>Classification: {item.severity} · Confidence: {formatPercent(item.confidence)}</p>
                <p>{item.message}</p>
                <p className="text-text-faint">{item.evidence}</p>
              </div>
            </details>
          ))}
        </div>
      )}
      {comparison.limitations.map((limitation) => (
        <p key={limitation} className="mt-2 text-xs text-text-faint">Limitation: {limitation}</p>
      ))}
    </div>
  )
}

function CoachingPanel({
  coaching,
  onUserObservation,
}: {
  coaching?: ApiCoachingResult
  onUserObservation?: (category: string, repNumber: number | null, note: string) => Promise<void>
}) {
  const [note, setNote] = useState('')
  const [saving, setSaving] = useState(false)
  if (!coaching) return null

  async function saveObservation() {
    if (!note.trim() || !onUserObservation) return
    setSaving(true)
    try {
      await onUserObservation('DEPTH_INCONSISTENCY', 2, note.trim())
      setNote('')
    } finally {
      setSaving(false)
    }

  }

  return (
    <div className="mt-5 border-t border-border pt-4">
      <h4 className="text-sm font-semibold text-text">LiftLab Coaching</h4>
      <p className="mt-1 text-xs text-text-faint">
        Evidence-gated suggestions · {coaching.version}
      </p>
      <div className="mt-3 rounded-lg border border-border bg-surface-2/40 p-3 text-xs text-text-muted">
        <p className="font-medium text-text">Evidence level: {coaching.evidence_level}</p>
        {coaching.recommendations.length === 0 ? (
          <p className="mt-2">No coaching recommendation is supported by the current evidence.</p>
        ) : (
          coaching.recommendations.map((item) => (
            <div key={item.id} className="mt-3 space-y-1">
              <p className="font-medium text-text">{item.category}</p>
              <p><span className="text-text">
                {item.source === 'MIXED'
                  ? 'Supported by both'
                  : item.source === 'USER'
                    ? 'Marked by athlete'
                    : 'Detected by LiftLab'}
                :
              </span> {item.summary}</p>
              <div className="mt-2 rounded border border-border/60 bg-surface/30 p-2">
                <p><span className="text-text">What LiftLab measured:</span> {item.cv_evidence ?? 'Unavailable'}</p>
                {item.user_evidence && (
                  <p className="mt-1"><span className="text-text">What you reported:</span> {item.user_evidence}</p>
                )}
                <p className="mt-1"><span className="text-text">What they mean together:</span> {item.combined_interpretation ?? item.summary}</p>
              </div>
              <p><span className="text-text">Recommended cue:</span> {item.cue}</p>
              <p><span className="text-text">Recommended drill:</span> {item.drill}</p>
              {item.accessory && <p><span className="text-text">Optional accessory:</span> {item.accessory}</p>}
              <p><span className="text-text">Dosage:</span> {item.dosage}</p>
              <p><span className="text-text">How to reassess:</span> {item.reassessment_metric}</p>
              <p className="text-text-faint">Limitation: {item.limitation}</p>
            </div>
          ))
        )}
        {coaching.user_confirmed_observations.map((item) => (
          <p key={item.id} className="mt-3 text-text-faint">
            Marked by athlete · {item.category}: {item.note}
          </p>
        ))}
        {coaching.limitations.map((item) => <p key={item} className="mt-2 text-text-faint">Limitation: {item}</p>)}
      </div>
      {onUserObservation && (
        <div className="mt-3 rounded-lg border border-border bg-surface-2/30 p-3">
          <p className="text-xs font-medium text-text">Mark a user-confirmed observation</p>
          <p className="mt-1 text-xs text-text-faint">This remains separate from LiftLab-detected evidence.</p>
          <textarea
            value={note}
            onChange={(event) => setNote(event.target.value)}
            placeholder="Example: Rep 2 did not reach enough depth."
            className="mt-2 w-full rounded border border-border bg-surface px-2 py-1 text-xs text-text"
            rows={2}
          />
          <button
            type="button"
            disabled={saving || !note.trim()}
            onClick={saveObservation}
            className="mt-2 rounded border border-accent/40 px-3 py-1 text-xs text-accent-strong disabled:opacity-50"
          >
            {saving ? 'Saving…' : 'Mark athlete observation'}
          </button>
        </div>
      )}
    </div>
  )
}

function ProfessionalCoachingPanel({
  professionalCoaching,
}: {
  professionalCoaching?: ApiProfessionalCoachingResult
}) {
  if (!professionalCoaching) return null
  const item = professionalCoaching.recommendation
  return (
    <div className="mt-5 border-t border-border pt-4">
      <h4 className="text-sm font-semibold text-text">Professional Coaching</h4>
      <p className="mt-1 text-xs text-text-faint">{professionalCoaching.version}</p>
      {!item ? (
        <p className="mt-3 text-xs text-text-muted">
          {professionalCoaching.status === 'NO_CORRECTION_REQUIRED'
            ? 'Technique looks stable. No major correction is needed; continue your current programming.'
            : professionalCoaching.limitations.join(' ')}
        </p>
      ) : (
        <div className="mt-3 space-y-3 rounded-lg border border-border bg-surface-2/40 p-3 text-xs text-text-muted">
          <div>
            <p className="font-medium text-text">Coach's take</p>
            <p className="mt-1">{item.coach_summary}</p>
            <p className="mt-2 font-medium text-text">Technique status: {item.overall_status}</p>
          </div>
          <div>
            <p className="font-medium text-text">Key findings</p>
            <ul className="mt-1 list-disc space-y-1 pl-4">
              {item.key_findings.map((finding) => <li key={finding}>{finding}</li>)}
            </ul>
          </div>
          <div>
            <p className="font-medium text-text">Why this matters</p>
            <p className="mt-1">{item.why_it_matters}</p>
          </div>
          <div>
            <p className="font-medium text-text">What I'd change</p>
            <p className="mt-1">{item.action}</p>
          </div>
          <div>
            <p className="font-medium text-text">What to do next</p>
            <p className="mt-1">{item.exercise} · {item.prescribed_load_min_kg ?? '—'}–{item.prescribed_load_max_kg ?? '—'} kg × {item.sets} × {item.reps}</p>
            <p className="mt-1">
              {item.load_percentage_min}–{item.load_percentage_max}% of {item.load_reference.replaceAll('_', ' ')}
              {' · '}Target RPE {item.target_rpe_min ?? 'Unavailable'}–{item.target_rpe_max ?? 'Unavailable'}
            </p>
            <p className="mt-1">
              {item.tempo ?? 'Tempo not specified'} · {item.pause ?? 'No pause specified'} · Rest {item.rest_seconds ?? 'Unavailable'} sec
            </p>
            <p className="mt-1">Cue: {item.primary_correction}</p>
            <p className="mt-1">Why this exercise: {item.why_this_intervention}</p>
          </div>
          <p><span className="font-medium text-text">Placement:</span> {item.placement}</p>
          <p><span className="font-medium text-text">Progression:</span> {item.progression_rule}</p>
          <p><span className="font-medium text-text">Reassessment:</span> {item.reassessment_metric}. {item.reassessment_target}</p>
          <p className="text-text-faint"><span className="font-medium text-text">Confidence:</span> {item.confidence}. {item.limitation}</p>
          <details className="rounded border border-border/60 p-2">
            <summary className="cursor-pointer font-medium text-text">Technical evidence</summary>
            <div className="mt-2 space-y-1">
              <p>Measured by LiftLab: {item.evidence}</p>
              <p>Measurement confidence: {item.measurement_confidence == null ? 'Unavailable' : `${(item.measurement_confidence * 100).toFixed(1)}%`}</p>
              <p>Interpreted by LiftLab: {item.interpretation}</p>
              <p>Source: {item.source}</p>
            </div>
          </details>
        </div>
      )}
    </div>
  )
}

function formatRpeRange(minimum: number | null, maximum: number | null): string {
  if (minimum == null && maximum == null) return 'Not recorded'
  if (minimum == null || maximum == null || minimum === maximum) return `${minimum ?? maximum}`
  return `${minimum}–${maximum}`
}

function RpeAnalysis({
  rpe,
  context,
  onReportedRpeSave,
}: {
  rpe?: ApiRpeResult
  context: ReturnType<typeof getVideoContext>
  onReportedRpeSave: (setId: number, minimum: number, maximum: number) => Promise<void>
}) {
  const [reportedMinimum, setReportedMinimum] = useState('')
  const [reportedMaximum, setReportedMaximum] = useState('')
  const [saving, setSaving] = useState(false)
  const [saveMessage, setSaveMessage] = useState<string | null>(null)

  if (!rpe) return null
  const estimate = rpe.estimate
  const canReport = context?.selectedSet != null
  async function saveReportedRpe() {
    const minimum = Number(reportedMinimum)
    const maximum = Number(reportedMaximum || reportedMinimum)
    if (!Number.isFinite(minimum) || minimum < 1 || minimum > 10 || !Number.isFinite(maximum) || maximum < minimum || maximum > 10) {
      setSaveMessage('Enter an RPE range from 1 to 10.')
      return
    }
    if (!context?.selectedSet) return
    setSaving(true)
    setSaveMessage(null)
    try {
      await onReportedRpeSave(context.selectedSet.id, minimum, maximum)
      setSaveMessage('Reported RPE saved to the training set.')
      setReportedMinimum('')
      setReportedMaximum('')
    } catch (error) {
      setSaveMessage(error instanceof Error ? error.message : 'Unable to save reported RPE.')
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="mt-5 border-t border-border pt-4">
      <h4 className="text-sm font-semibold text-text">RPE Analysis</h4>
      <p className="mt-1 text-xs text-text-faint">Persisted estimation record · {estimate.estimator_version}</p>
      <div className="mt-3 grid gap-3 text-xs text-text-muted sm:grid-cols-4">
        <Metric label="Target RPE" value={formatRpeRange(rpe.planned.target_rpe_min, rpe.planned.target_rpe_max)} />
        <Metric label="Reported RPE" value={formatRpeRange(rpe.actual.reported_rpe_min, rpe.actual.reported_rpe_max)} />
        <Metric label="LiftLab estimate" value={formatRpeRange(estimate.estimated_rpe_min, estimate.estimated_rpe_max)} />
        <Metric label="Confidence" value={estimate.confidence} />
      </div>
      <div className="mt-3 grid gap-3 sm:grid-cols-2">
        <div className="rounded-lg border border-border bg-surface-2/40 p-3">
          <p className="text-xs font-medium text-text">Rep degradation: {estimate.degradation}</p>
          <ul className="mt-2 space-y-1 text-xs text-text-muted">
            {estimate.degradation_evidence.map((item) => <li key={item}>• {item}</li>)}
          </ul>
        </div>
        <div className="rounded-lg border border-border bg-surface-2/40 p-3">
          <p className="text-xs font-medium text-text">RPE comparison</p>
          <p className="mt-2 text-xs text-text-muted">{estimate.comparison_state}</p>
          {estimate.comparison_observation && <p className="mt-1 text-xs text-text-faint">{estimate.comparison_observation}</p>}
        </div>
      </div>
      <details className="mt-3 rounded-lg border border-border bg-surface-2/30 p-3">
        <summary className="cursor-pointer text-xs font-medium text-text">View detailed RPE evidence</summary>
        <div className="mt-2 space-y-1 text-xs text-text-muted">
          {estimate.supporting_evidence.map((item) => <p key={item}>• {item}</p>)}
          {estimate.evidence_limitations.map((item) => <p key={item} className="text-text-faint">Limitation: {item}</p>)}
          {estimate.reason && <p className="text-text-faint">Reason: {estimate.reason}</p>}
          <p>Estimation method: {estimate.estimation_method}</p>
          <p>Estimator version: {estimate.estimator_version}</p>
        </div>
      </details>
      {canReport && (
        <div className="mt-3 rounded-lg border border-border bg-surface-2/30 p-3">
          <p className="text-xs font-medium text-text">Record reported RPE</p>
          <div className="mt-2 flex flex-wrap items-end gap-2">
            <label className="text-xs text-text-muted">
              Minimum
              <input value={reportedMinimum} onChange={(event) => setReportedMinimum(event.target.value)} type="number" min="1" max="10" step="0.5" className="ml-2 w-20 rounded border border-border bg-surface px-2 py-1 text-text" />
            </label>
            <label className="text-xs text-text-muted">
              Maximum
              <input value={reportedMaximum} onChange={(event) => setReportedMaximum(event.target.value)} type="number" min="1" max="10" step="0.5" className="ml-2 w-20 rounded border border-border bg-surface px-2 py-1 text-text" />
            </label>
            <button type="button" disabled={saving} onClick={saveReportedRpe} className="rounded border border-accent/40 px-3 py-1 text-xs text-accent-strong disabled:opacity-50">
              {saving ? 'Saving…' : 'Save'}
            </button>
          </div>
          {saveMessage && <p className="mt-2 text-xs text-text-faint">{saveMessage}</p>}
        </div>
      )}
      <p className="mt-3 text-xs text-text-faint">
        RPE is an estimate from stored performance evidence, not a physiological measurement. Video alone cannot establish exact RPE.
      </p>
    </div>
  )
}

function PersonalInterpretation({ interpretation }: { interpretation?: ApiInterpretation }) {
  if (!interpretation) return null
  return (
    <div className="mt-5 border-t border-border pt-4">
      <h4 className="text-sm font-semibold text-text">Personal Interpretation</h4>
      <p className="mt-1 text-xs text-text-faint">
        Evidence-grounded interpretation · {interpretation.interpretation_version}
      </p>
      <div className="mt-3 rounded-lg border border-border bg-surface-2/40 p-3">
        <p className="text-xs font-medium text-text">Status: {interpretation.status}</p>
        {interpretation.overall && (
          <>
            <p className="mt-2 text-sm text-text">{interpretation.overall.statement}</p>
            <p className="mt-2 text-xs text-text-muted">
              Confidence: {interpretation.overall.confidence} · {interpretation.overall.baseline_comparison}
            </p>
            {interpretation.overall.limitations.map((item) => (
              <p key={item} className="mt-1 text-xs text-text-faint">Limitation: {item}</p>
            ))}
          </>
        )}
      </div>
      <div className="mt-3 space-y-2">
        {interpretation.interpretations
          .filter((item) => item.category !== 'OVERALL')
          .map((item) => (
            <details key={item.id} className="rounded-lg border border-border bg-surface-2/30 p-3">
              <summary className="cursor-pointer text-xs font-medium text-text">
                {item.category} · {item.interpretation_type}
              </summary>
              <p className="mt-2 text-sm text-text">{item.statement}</p>
              <p className="mt-1 text-xs text-text-muted">{item.baseline_comparison}</p>
              {item.evidence.map((evidence) => (
                <p key={evidence} className="mt-1 text-xs text-text-faint">Evidence: {evidence}</p>
              ))}
              {item.limitations.map((limitation) => (
                <p key={limitation} className="mt-1 text-xs text-text-faint">Limitation: {limitation}</p>
              ))}
            </details>
          ))}
      </div>
    </div>
  )
}

const baselineRows = [
  { key: 'knee_angle_bottom', unit: '°' },
  { key: 'hip_angle_bottom', unit: '°' },
  { key: 'torso_angle_bottom', unit: '°' },
  { key: 'torso_angle_ascent_change', unit: '°' },
  { key: 'descent_duration_seconds', unit: 's' },
  { key: 'ascent_duration_seconds', unit: 's' },
]

function PersonalBaseline({ baseline }: { baseline: ApiBaseline | null }) {
  return (
    <div className="mt-5 border-t border-border pt-4">
      <h4 className="text-sm font-semibold text-text">Personal Baseline</h4>
      {!baseline ? (
        <p className="mt-2 text-xs text-text-faint">Baseline data unavailable.</p>
      ) : (
        <>
          <div className="mt-3 grid gap-3 text-xs text-text-muted sm:grid-cols-3">
            <Metric label="Baseline status" value={baseline.state} />
            <Metric label="Videos included" value={baseline.videos_included} />
            <Metric label="Valid reps included" value={baseline.valid_reps_included} />
          </div>
          {baseline.state === 'INSUFFICIENT_DATA' && (
            <p className="mt-3 text-xs text-text-faint">
              Not enough historical squat videos to establish a personal baseline.
            </p>
          )}
          {baseline.strength && (
            <p className="mt-2 text-xs text-text-faint">Sample strength: {baseline.strength}</p>
          )}
          <div className="mt-3 overflow-x-auto">
            <table className="w-full min-w-[620px] text-left text-xs">
              <thead className="text-text-faint">
                <tr>
                  <th className="pb-2 font-medium">Metric</th>
                  <th className="pb-2 font-medium">Personal baseline</th>
                  <th className="pb-2 font-medium">Current</th>
                  <th className="pb-2 font-medium">Difference</th>
                </tr>
              </thead>
              <tbody className="text-text-muted">
                {baselineRows.map((row) => {
                  const metric = baseline.metrics.find((item) => item.key === row.key)
                  const current = baseline.current[row.key] ?? null
                  const difference = baseline.deviations.find((item) => item.key === row.key)?.difference ?? null
                  return (
                    <tr key={row.key} className="border-t border-border/60">
                      <td className="py-2 text-text">{metric?.label ?? row.key}</td>
                      <td className="py-2">{formatMetric(metric?.median ?? null, row.unit)}</td>
                      <td className="py-2">{formatMetric(current, row.unit)}</td>
                      <td className="py-2">{formatSignedMetric(difference, row.unit)}</td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
          {baseline.trends.length > 0 && (
            <div className="mt-3">
              <p className="text-xs font-medium text-text">Observed trends</p>
              <ul className="mt-1 space-y-1 text-xs text-text-muted">
                {baseline.trends.map((trend) => (
                  <li key={trend.key}>
                    {trend.label}: {trend.direction.toLowerCase()} ({formatTrendChange(trend.change, trend.key)})
                  </li>
                ))}
              </ul>
            </div>
          )}
        </>
      )}
    </div>
  )
}

function Metric({ label, value }: { label: string; value: string | number }) {
  return (
    <div>
      <p className="text-text-faint">{label}</p>
      <p className="mt-1 font-medium text-text">{value}</p>
    </div>
  )
}

function TrajectoryChart({
  title,
  data,
  color,
  reversed = false,
}: {
  title: string
  data: Array<{ time: number; value: number }>
  color: string
  reversed?: boolean
}) {
  if (data.length < 2) {
    return (
      <div className="rounded-lg border border-border bg-surface-2/40 p-3 text-xs text-text-faint">
        {title}: Not available
      </div>
    )
  }
  return (
    <div className="rounded-lg border border-border bg-surface-2/40 p-3">
      <p className="mb-2 text-xs font-medium text-text-muted">{title}</p>
      <div className="h-36">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data}>
            <XAxis dataKey="time" tick={{ fontSize: 9 }} stroke="#667085" />
            <YAxis reversed={reversed} tick={{ fontSize: 9 }} stroke="#667085" />
            <Tooltip formatter={(value) => typeof value === 'number' ? value.toFixed(3) : value} />
            <Line type="monotone" dataKey="value" stroke={color} dot={false} strokeWidth={2} />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  )
}

function RepComparison({ reps }: { reps: NonNullable<ApiVideo['analysis_result']>['reps'] }) {
  if (reps.length < 2) return null
  const first = reps[0]
  const second = reps[1]
  const rows: Array<[string, number | null, number | null, string]> = [
    ['Duration', first.duration_seconds, second.duration_seconds, 's'],
    ['Descent time', first.descent_duration_seconds, second.descent_duration_seconds, 's'],
    ['Ascent time', first.ascent_duration_seconds, second.ascent_duration_seconds, 's'],
    ['Raw depth offset', first.hip_knee_vertical_offset, second.hip_knee_vertical_offset, ''],
    ['Knee angle at bottom', first.knee_angle_bottom, second.knee_angle_bottom, '°'],
    ['Bottom torso angle', first.torso_angle_bottom, second.torso_angle_bottom, '°'],
    ['Torso angle change', first.torso_angle_change, second.torso_angle_change, '°'],
    ['Hip vertical displacement', first.hip_vertical_displacement, second.hip_vertical_displacement, ' normalized'],
    ['Knee vertical displacement', first.knee_vertical_displacement, second.knee_vertical_displacement, ' normalized'],
    ['Confidence', first.confidence, second.confidence, '%'],
  ]
  return (
    <div className="mt-4 overflow-x-auto">
      <p className="mb-2 text-xs font-medium text-text-muted">Rep comparison · rep-specific values</p>
      <table className="w-full min-w-[560px] text-left text-xs">
        <thead className="text-text-faint">
          <tr>
            <th className="pb-2 font-medium">Metric</th>
            <th className="pb-2 font-medium">Rep 1</th>
            <th className="pb-2 font-medium">Rep 2</th>
            <th className="pb-2 font-medium">Difference</th>
          </tr>
        </thead>
        <tbody className="text-text-muted">
          {rows.map(([label, firstValue, secondValue, suffix]) => (
            <tr key={label} className="border-t border-border/60">
              <td className="py-2 text-text">{label}</td>
              <td className="py-2">{formatComparisonValue(firstValue, suffix)}</td>
              <td className="py-2">{formatComparisonValue(secondValue, suffix)}</td>
              <td className="py-2">
                {firstValue == null || secondValue == null
                  ? 'Unavailable'
                  : formatComparisonValue(secondValue - firstValue, suffix)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function formatMetric(value: number | null, suffix = ''): string {
  return value == null ? 'Unavailable' : `${value.toFixed(3)}${suffix}`
}

function formatSignedMetric(value: number | null, suffix = ''): string {
  if (value == null) return 'Unavailable'
  return `${value >= 0 ? '+' : ''}${value.toFixed(3)}${suffix}`
}

function formatTrendChange(value: number, key: string): string {
  if (key === 'rep_consistency') return `${value >= 0 ? '+' : ''}${(value * 100).toFixed(1)}%`
  return formatSignedMetric(value, key.includes('duration') ? 's' : '°')
}

function formatPreviewMetric(
  label: string,
  result: NonNullable<ApiVideo['analysis_result']> | null,
): string {
  if (!result) return 'Not available'
  if (label === 'Rep count') return String(validRepCount(result))
  if (label === 'Aggregate depth') {
    const kneeAngle = result.average_knee_angle_bottom
    const rawOffset = result.average_hip_knee_vertical_offset
    if (kneeAngle == null && rawOffset == null) return 'Not available'
    return `${kneeAngle == null ? 'Angle unavailable' : `${kneeAngle.toFixed(1)}° knee`} · ${formatMetric(rawOffset, ' normalized')}`
  }
  if (label === 'Rep consistency') return formatPercent(result.rep_consistency)
  return 'Not available'
}

function formatPercent(value: number | null): string {
  return value == null ? 'Unavailable' : `${(value * 100).toFixed(0)}%`
}

function formatComparisonValue(value: number | null, suffix: string): string {
  if (value == null) return 'Unavailable'
  if (suffix === '%') return `${(value * 100).toFixed(0)}%`
  return `${value.toFixed(3)}${suffix}`
}

function formatObservationValue(value: number | null, unit: string | null): string {
  if (value == null) return 'Unavailable'
  return `${value.toFixed(3)}${unit ? ` ${unit}` : ''}`
}

function parseTrajectory(json: string | null, key: 'hip_y' | 'torso_angle'): Array<{ time: number; value: number }> {
  if (!json) return []
  try {
    const points = JSON.parse(json) as Array<{ timestamp_seconds?: number; [key: string]: number | undefined }>
    return points.flatMap((point) => {
      const time = point.timestamp_seconds
      const value = point[key]
      return time == null || value == null ? [] : [{ time, value }]
    })
  } catch {
    return []
  }
}

function parseRepTrajectory(
  json: string | null | undefined,
  key: 'y' | 'angle',
): Array<{ time: number; value: number }> {
  if (!json) return []
  try {
    const points = JSON.parse(json) as Array<{
      timestamp_seconds?: number
      [key: string]: number | undefined
    }>
    return points.flatMap((point) => {
      const time = point.timestamp_seconds
      const value = point[key]
      return time == null || value == null ? [] : [{ time, value }]
    })
  } catch {
    return []
  }
}

function formatBytes(bytes: number): string {
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

function formatDuration(seconds: number): string {
  const minutes = Math.floor(seconds / 60)
  const remainingSeconds = Math.floor(seconds % 60).toString().padStart(2, '0')
  return `${minutes}:${remainingSeconds}`
}
