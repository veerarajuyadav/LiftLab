const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ??
  import.meta.env.VITE_API_URL ??
  'http://127.0.0.1:8000'

export type ApiLift = 'squat' | 'bench' | 'deadlift' | 'other'
export type ApiSessionStatus = 'completed' | 'in-progress' | 'planned' | 'partial' | 'missed' | 'modified'

export interface ApiAthlete {
  id: number
  name: string
  experience_level: string
  bodyweight: number
  weight_class: string
  units: string
  primary_goal: string | null
  secondary_goal: string | null
  target_lift: string | null
  target_value: number | null
  target_date: string | null
  competition_date: string | null
  target_weight_class: string | null
}

export interface ApiRecoveryCheckIn {
  id: number
  athlete_id: number
  check_in_date: string
  sleep_hours: number | null
  sleep_quality: number | null
  sleep_consistency: number | null
  readiness: number | null
  soreness: number | null
  energy: number | null
  motivation: number | null
  stress: number | null
  training_readiness: number | null
  pain_present: boolean
  pain_location: string | null
  pain_severity: number | null
  pain_exercise: string | null
  pain_trend: string | null
  pain_affects_training: boolean | null
  notes: string | null
  created_at: string
  updated_at: string
}

export interface ApiRecoveryCheckInInput {
  check_in_date: string
  sleep_hours?: number | null
  sleep_quality?: number | null
  sleep_consistency?: number | null
  readiness?: number | null
  soreness?: number | null
  energy?: number | null
  motivation?: number | null
  stress?: number | null
  training_readiness?: number | null
  pain_present: boolean
  pain_location?: string | null
  pain_severity?: number | null
  pain_exercise?: string | null
  pain_trend?: string | null
  pain_affects_training?: boolean | null
  notes?: string | null
}

export interface ApiRecoverySummary {
  athlete_id: number
  status: string
  classification_basis: string
  window_days: number
  check_in_count: number
  adherence: number
  sleep: { average_hours: number | null; average_quality: number | null; trend: string; data_state: string }
  readiness: { average: number | null; data_state: string }
  soreness: { average: number | null; data_state: string }
  energy: { average: number | null; data_state: string }
  stress: { average: number | null; data_state: string }
  motivation: { average: number | null; data_state: string }
  pain: { present_count: number; trend: string; data_state: string; athlete_reported: boolean }
}

export interface ApiCoachConversation {
  id: number
  athlete_id: number
  title: string | null
  status: string
  created_at: string
  updated_at: string
}

export interface ApiCoachMessage {
  id: number
  role: 'user' | 'assistant'
  content: string
  structured_response: ApiCoachResponse | ApiCoachUnavailable | null
  provider: string | null
  model: string | null
  created_at: string
}

export interface ApiCoachResponse {
  status?: string
  version?: string
  response: {
    summary: string
    current_situation: string
    evidence: Array<{ statement: string; source?: string; data_state?: string }>
    hypotheses: string[]
    missing_information: string[]
    recommendation: {
      action: string
      exercise?: string | null
      load?: string | null
      sets?: number | null
      reps?: number | null
      target_rpe?: string | null
      frequency?: string | null
      duration?: string | null
    } | null
    why: string
    reassessment: string
    confidence: string
    limitations: string[]
  }
  validation?: { status: string; errors: string[] }
  semantic_validation?: {
    status: 'ACCEPTED' | 'MODIFIED' | 'REJECTED'
    violations: string[]
    warnings: string[]
    provenance_issues: string[]
    unsupported_claims: string[]
    recommendation_valid: boolean
  }
  tool_trace?: Array<{ tool: string; arguments: Record<string, unknown>; result_summary: string }>
}

export interface ApiCoachUnavailable {
  status: 'AI_COACH_UNAVAILABLE' | 'AI_COACH_ERROR'
  version: string
  message: string
  context?: Record<string, unknown>
  tool_trace?: Array<{ tool: string; arguments: Record<string, unknown>; result_summary: string }>
}

export interface ApiExercise {
  id: number
  name: string
  lift_type: ApiLift
}

export interface ApiSet {
  id: number
  session_id: number
  exercise_id: number
  set_number: number
  source_prescription: string | null
  planned_weight_kg: number | null
  planned_reps: number | null
  target_rpe_min: number | null
  target_rpe_max: number | null
  actual_weight_kg: number | null
  actual_reps: number | null
  actual_rpe_min: number | null
  actual_rpe_max: number | null
  status: string
  notes: string | null
  exercise: ApiExercise
}

export interface ApiTrainingBlock {
  id: number
  name: string
  phase: number | null
  week_number: number
  total_weeks: number
  start_date: string | null
  end_date: string | null
  status: string
}

export interface ApiSession {
  id: number
  date: string | null
  training_block_id: number
  week_number: number
  day: string
  session_type: string
  notes: string | null
  status: ApiSessionStatus
  training_block: ApiTrainingBlock
  sets: ApiSet[]
}

export interface ApiAnalysisResult {
  id: number
  video_id: number
  analysis_status: string
  analyzed_at: string | null
  analyzer_version: string | null
  error_message: string | null
  view_type: string | null
  view_confidence: number | null
  view_evidence: string | null
  video_width: number | null
  video_height: number | null
  video_fps: number | null
  video_frame_count: number | null
  video_duration_seconds: number | null
  video_codec: string | null
  total_reps: number | null
  average_rep_duration: number | null
  average_descent_duration: number | null
  average_ascent_duration: number | null
  rep_consistency: number | null
  average_torso_angle: number | null
  maximum_torso_angle: number | null
  average_depth_metric: number | null
  average_knee_angle_bottom: number | null
  average_hip_angle_bottom: number | null
  confidence_score: number | null
  average_hip_knee_vertical_offset: number | null
  processed_frame_count: number | null
  valid_pose_frame_count: number | null
  pose_detection_percentage: number | null
  average_pose_confidence: number | null
  bilateral_landmark_percentage: number | null
  processing_time_seconds: number | null
  rep_detection_confidence: number | null
  measurement_confidence: number | null
  quality_status: string | null
  hip_trajectory_json: string | null
  torso_angle_trajectory_json: string | null
  frames: ApiAnalysisFrame[]
  reps: ApiRepAnalysis[]
}

export interface ApiAnalysisFrame {
  id: number
  frame_index: number
  timestamp_seconds: number
  landmarks_json: string
  pose_confidence: number | null
}

export interface ApiRepAnalysis {
  id: number
  rep_number: number
  start_frame: number
  bottom_frame: number
  end_frame: number
  duration_seconds: number | null
  descent_duration_seconds: number | null
  ascent_duration_seconds: number | null
  depth_metric: number | null
  hip_knee_vertical_offset: number | null
  torso_angle_start: number | null
  torso_angle_bottom: number | null
  torso_angle_ascent: number | null
  torso_angle_mid_ascent: number | null
  torso_angle_end: number | null
  torso_angle_change: number | null
  torso_angle_ascent_change: number | null
  hip_angle_start: number | null
  hip_angle_bottom: number | null
  hip_angle_end: number | null
  knee_angle_start: number | null
  knee_angle_bottom: number | null
  knee_angle_end: number | null
  torso_angle_max: number | null
  knee_travel: number | null
  hip_travel: number | null
  hip_horizontal_displacement: number | null
  hip_vertical_displacement: number | null
  knee_horizontal_displacement: number | null
  knee_vertical_displacement: number | null
  heel_position_change: number | null
  left_right_difference: number | null
  confidence: number | null
  hip_trajectory_json: string | null
  knee_trajectory_json: string | null
  torso_angle_trajectory_json: string | null
}

export interface ApiVideo {
  id: number
  original_filename: string | null
  stored_filename: string | null
  file_path: string
  mime_type: string | null
  file_size_bytes: number | null
  duration_seconds: number | null
  lift_type: ApiLift | null
  training_session_id: number | null
  set_id: number | null
  uploaded_at: string | null
  processing_status: string
  analysis_result: ApiAnalysisResult | null
}

export interface ApiTrainingContext {
  session: ApiSession
  set: ApiSet | null
}

export interface ApiBaselineMetric {
  key: string
  label: string
  median: number | null
  mad: number | null
  sample_count: number
  robust_lower: number | null
  robust_upper: number | null
}

export interface ApiBaselineDeviation {
  key: string
  label: string
  current: number | null
  baseline: number | null
  difference: number | null
}

export interface ApiBaselineVideoContext {
  video_id: number
  session_id: number | null
  set_id: number | null
  exercise: string | null
  load_kg: number | null
  planned_reps: number | null
  actual_reps: number | null
  target_rpe: number | null
  actual_rpe: number | null
  week_number: number | null
  phase: number | null
  date: string | null
}

export interface ApiBaselineExcludedVideo {
  video_id: number
  reason: string
}

export interface ApiBaselineTrend {
  key: string
  label: string
  direction: string
  change: number
  sample_count: number
}

export interface ApiBaseline {
  video_id: number
  state: string
  strength: string | null
  videos_included: number
  valid_reps_included: number
  metrics: ApiBaselineMetric[]
  current: Record<string, number | null>
  deviations: ApiBaselineDeviation[]
  included_videos: ApiBaselineVideoContext[]
  excluded_videos: ApiBaselineExcludedVideo[]
  trends: ApiBaselineTrend[]
}

export interface ApiObservation {
  rep_number: number | null
  category: string
  metric: string
  observation_type: string
  observed_value: number | null
  baseline_value: number | null
  deviation: number | null
  deviation_unit: string | null
  confidence: number
  severity: string
  evidence: string
  message: string
  observation_version: string
}

export interface ApiWithinVideoComparison {
  id: number
  rep_a: number
  rep_b: number
  category: string
  metric: string
  value_a: number
  value_b: number
  difference: number
  difference_unit: string
  relative_difference: number | null
  confidence: number
  severity: string
  evidence: string
  message: string
  comparison_type: string
  comparison_version: string
  created_at: string
  updated_at: string
}

export interface ApiWithinVideoResult {
  video_id: number
  comparison_version: string
  comparisons: ApiWithinVideoComparison[]
  summary: string
  limitations: string[]
}

export interface ApiCoachingRecommendation {
  id: number
  source: string
  category: string
  evidence_level: string
  pattern: string
  summary: string
  cv_evidence: string | null
  user_evidence: string | null
  combined_interpretation: string | null
  cue: string
  drill: string
  accessory: string | null
  dosage: string
  reassessment_metric: string
  limitation: string
  status: string
  intervention_version: string
  created_at: string
  updated_at: string
}

export interface ApiCoachingResult {
  video_id: number
  version: string
  evidence_level: string
  recommendations: ApiCoachingRecommendation[]
  limitations: string[]
  user_confirmed_observations: Array<{
    id: number
    category: string
    rep_number: number | null
    note: string
    source: string
    created_at: string
  }>
}

export interface ApiProfessionalCoachingRecommendation {
  id: number
  version: string
  source: string
  technique_issue: string
  technical_finding: string
  evidence: string
  interpretation: string
  coach_summary: string | null
  overall_status: string | null
  key_findings: string[]
  why_it_matters: string | null
  action: string | null
  confidence: string
  measurement_confidence: number | null
  priority: string
  exercise: string
  why_this_intervention: string
  primary_correction: string
  sets: number
  reps: number
  load_percentage_min: number | null
  load_percentage_max: number | null
  load_reference: string
  reference_load_kg: number | null
  prescribed_load_min_kg: number | null
  prescribed_load_max_kg: number | null
  target_rpe_min: number | null
  target_rpe_max: number | null
  tempo: string | null
  pause: string | null
  rest_seconds: number | null
  frequency: string
  duration_weeks: number
  placement: string
  progression_rule: string
  regression_rule: string
  reassessment_metric: string
  reassessment_target: string
  limitation: string
  data_flags: string[]
  status: string
}

export interface ApiProfessionalCoachingResult {
  video_id: number
  version: string
  status: string
  recommendation: ApiProfessionalCoachingRecommendation | null
  limitations: string[]
}

export interface ApiRpeResult {
  video_id: number
  exercise: ApiLift | null
  planned: {
    weight_kg: number | null
    reps: number | null
    target_rpe_min: number | null
    target_rpe_max: number | null
  }

  actual: {
    weight_kg: number | null
    reps: number | null
    reported_rpe_min: number | null
    reported_rpe_max: number | null
    status: string | null
  }
  estimate: {
    estimated_rpe_min: number | null
    estimated_rpe_max: number | null
    confidence: string
    estimation_method: string
    evidence_available: boolean
    evidence_limitations: string[]
    degradation: string
    degradation_evidence: string[]
    supporting_evidence: string[]
    comparison_state: string
    comparison_observation: string | null
    reason: string | null
    estimator_version: string
    created_at: string
    updated_at: string
  }
  historical: {
    sample_count: number
    reported_sample_count: number
    estimated_sample_count: number
    reported_rpe_median: number | null
    estimated_rpe_median: number | null
    rows: Array<{
      video_id: number
      reported_rpe: number | null
      estimated_rpe: number | null
    }>
  }
}

export interface ApiInterpretationItem {
  id: number
  observation_id: number | null
  category: string
  interpretation_type: string
  statement: string
  evidence: string[]
  confidence: string
  severity: string
  baseline_comparison: string
  training_context: Record<string, unknown>
  limitations: string[]
  created_at: string
  updated_at: string
}

export interface ApiInterpretation {
  video_id: number
  interpretation_version: string
  status: string
  overall: {
    statement: string
    evidence: string[]
    confidence: string
    severity: string
    baseline_comparison: string
    limitations: string[]
  } | null
  interpretations: ApiInterpretationItem[]
}

function getResponseMessage(body: string, fallback: string): string {
  if (!body) return fallback
  try {
    const parsed = JSON.parse(body) as { detail?: unknown }
    if (typeof parsed.detail === 'string') return parsed.detail
    if (Array.isArray(parsed.detail)) {
      return parsed.detail
        .map((item) => {
          if (typeof item === 'object' && item !== null && 'msg' in item) {
            return String(item.msg)
          }
          return String(item)
        })
        .join('; ')
    }
  } catch {
    // The backend may return plain text for a proxy or server error.
  }
  return body
}

async function fetchFromApi(path: string, init?: RequestInit): Promise<Response> {
  try {
    return await fetch(`${API_BASE_URL}${path}`, init)
  } catch (error) {
    console.error('LiftLab API request failed', { path, error })
    throw new Error(
      `Cannot connect to LiftLab backend at ${API_BASE_URL}. Make sure FastAPI is running on the configured API URL.`,
    )
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetchFromApi(path, {
    headers: { 'Content-Type': 'application/json' },
    ...init,
  })

  if (!response.ok) {
    const body = await response.text()
    throw new Error(getResponseMessage(body, `Request failed with status ${response.status}`))
  }

  return response.status === 204 ? (undefined as T) : response.json()
}

export function getSessions(): Promise<ApiSession[]> {
  return request<ApiSession[]>('/api/sessions')
}

export function getAthlete(): Promise<ApiAthlete> {
  return request<ApiAthlete>('/api/athlete')
}

export function createRecoveryCheckIn(
  athleteId: number,
  values: ApiRecoveryCheckInInput,
): Promise<ApiRecoveryCheckIn> {
  return request<ApiRecoveryCheckIn>(`/api/athletes/${athleteId}/check-ins`, {
    method: 'POST',
    body: JSON.stringify(values),
  })
}

export function getRecoverySummary(athleteId: number): Promise<ApiRecoverySummary> {
  return request<ApiRecoverySummary>(`/api/athletes/${athleteId}/recovery-summary`)
}

export function getCoachConversations(athleteId: number): Promise<ApiCoachConversation[]> {
  return request<ApiCoachConversation[]>(`/api/athletes/${athleteId}/coach/conversations`)
}

export function getCoachConversation(athleteId: number, conversationId: number): Promise<{
  id: number
  messages: ApiCoachMessage[]
  decisions: Array<{ id: number; status: string; recommendation: Record<string, unknown>; validation_status: string; validation_errors: string[] }>
}> {
  return request(`/api/athletes/${athleteId}/coach/conversations/${conversationId}`)
}

export function sendCoachMessage(athleteId: number, content: string, conversationId?: number): Promise<{
  conversation_id: number
  message_id: number
  status: string
  response?: ApiCoachResponse['response']
  validation?: { status: string; errors: string[] }
  semantic_validation?: ApiCoachResponse['semantic_validation']
  message?: string
  tool_trace?: ApiCoachResponse['tool_trace']
  trace_summary?: {
    detected_intent: string
    classifier_confidence: number
    relevant_lift: string | null
    recommendation_requested: boolean
    tools_selected: string[]
    tools_executed: string[]
    evidence_ids_produced: string[]
    tools_skipped: Record<string, string>
    context_size: number
    prompt_size: number
  }
}> {
  return request(`/api/athletes/${athleteId}/coach/messages`, {
    method: 'POST',
    body: JSON.stringify({ conversation_id: conversationId, content }),
  })
}

export function getVideos(): Promise<ApiVideo[]> {
  return request<ApiVideo[]>('/api/videos')
}

export function getVideoBaseline(videoId: number): Promise<ApiBaseline> {
  return request<ApiBaseline>(`/api/videos/${videoId}/baseline`)
}

export function getVideoObservations(videoId: number): Promise<{
  video_id: number
  observation_version: string
  observations: ApiObservation[]
}> {
  return request(`/api/videos/${videoId}/observations`)
}

export function getVideoWithinComparisons(videoId: number): Promise<ApiWithinVideoResult> {
  return request<ApiWithinVideoResult>(`/api/videos/${videoId}/within-video`)
}

export function getVideoCoaching(videoId: number): Promise<ApiCoachingResult> {
  return request<ApiCoachingResult>(`/api/videos/${videoId}/coaching`)
}

export function getProfessionalCoaching(videoId: number): Promise<ApiProfessionalCoachingResult> {
  return request<ApiProfessionalCoachingResult>(`/api/videos/${videoId}/professional-coaching`)
}

export function addUserConfirmedObservation(
  videoId: number,
  category: string,
  repNumber: number | null,
  note: string,
): Promise<ApiCoachingResult['user_confirmed_observations'][number]> {
  return request(`/api/videos/${videoId}/coaching/user-observation`, {
    method: 'POST',
    body: JSON.stringify({ category, rep_number: repNumber, note }),
  })
}

export function getVideoRpe(videoId: number): Promise<ApiRpeResult> {
  return request<ApiRpeResult>(`/api/videos/${videoId}/rpe`)
}

export function getVideoInterpretation(videoId: number): Promise<ApiInterpretation> {
  return request<ApiInterpretation>(`/api/videos/${videoId}/interpretation`)
}

export function updateSet(
  setId: number,
  values: Pick<ApiSet, 'actual_rpe_min' | 'actual_rpe_max'>,
): Promise<ApiSet> {
  return request<ApiSet>(`/api/sets/${setId}`, {
    method: 'PATCH',
    body: JSON.stringify(values),
  })
}

export function updateVideoTrainingContext(
  videoId: number,
  sessionId: number | null,
  setId: number | null,
): Promise<ApiVideo> {
  return request<ApiVideo>(`/api/videos/${videoId}/training-context`, {
    method: 'PATCH',
    body: JSON.stringify({ session_id: sessionId, set_id: setId }),
  })
}

export async function uploadVideo(
  file: File,
  liftType: ApiLift,
  trainingSessionId?: number,
  setId?: number,
  durationSeconds?: number | null,
): Promise<ApiVideo> {
  const formData = new FormData()
  formData.append('file', file)
  formData.append('lift_type', liftType)
  if (trainingSessionId !== undefined) formData.append('training_session_id', String(trainingSessionId))
  if (setId !== undefined) formData.append('set_id', String(setId))
  if (durationSeconds != null) formData.append('duration_seconds', String(durationSeconds))

  const response = await fetchFromApi('/api/videos', { method: 'POST', body: formData })
  if (!response.ok) {
    const body = await response.text()
    throw new Error(getResponseMessage(body, `Video upload failed with status ${response.status}`))
  }
  return response.json()
}

export function queueVideoProcessing(videoId: number): Promise<ApiVideo> {
  return request<ApiVideo>(`/api/videos/${videoId}/process`, { method: 'POST' })
}

export function deleteVideo(videoId: number): Promise<void> {
  return request<void>(`/api/videos/${videoId}`, { method: 'DELETE' })
}
