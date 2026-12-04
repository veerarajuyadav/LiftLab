# LiftLab

LiftLab is a dark-first powerlifting analysis and programming dashboard. The
frontend remains a local demo UI while the new backend provides the first
SQLite data foundation for athlete and training records.

## Start the frontend

Requirements: Node.js 20+ and npm.

```bash
npm install
npm run dev
```

The frontend uses `http://127.0.0.1:8000` by default for the local API. To
override it, create a `.env.local` file with:

```text
VITE_API_BASE_URL=http://127.0.0.1:8000
```

Open the local URL printed by Vite. Frontend checks:

```bash
npm run lint
npm run build
```

## Start the backend

From the repository root on Windows:

```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python seed.py
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

The API runs at `http://127.0.0.1:8000`. The seed command creates local
`backend/liftlab.db` foundation data (athlete, canonical Phase 3 block, and
exercise variations). It does not create demo training sessions.

Import confirmed training history with:

```powershell
python import_history.py E:\LiftLab_real_training_history_W1-W10.csv
```

The importer replaces prior imported/demo sessions, preserves non-imported
planned sessions in the canonical Phase 3 block, and is safe to run again.
Unknown dates and incomplete prescriptions remain null rather than being
inferred.

## Video analysis foundation

The Analyze page now supports local MP4/MOV selection, browser preview,
metadata display, session/set association, upload, deletion, and synchronous
local squat analysis. Uploaded files are stored under:

```text
backend/uploads/videos/
```

The server generates a UUID-based stored filename and keeps the original
filename only as metadata. Video metadata and the future analysis boundary are
available through:

```text
POST   /api/videos
GET    /api/videos
GET    /api/videos/{id}
POST   /api/videos/{id}/process
DELETE /api/videos/{id}
```

`POST /api/videos/{id}/process` validates and decodes the video with OpenCV,
extracts MediaPipe Pose landmarks, segments measurable squat repetitions, and
stores frame observations and rep-level kinematics. It supports squat videos
only in this version. Processing failures are stored as `FAILED` with an
explicit error message; no values are fabricated when pose visibility is
insufficient.

The current measurement layer stores video metadata, normalized landmarks,
pose confidence, rep boundaries, a raw hip-to-knee vertical offset, torso
angles, hip/knee joint angles, body-scale-normalized hip and knee trajectories,
heel-position change, left/right movement difference, timing, trajectories, and
measurement confidence. These values are
measurements only and are not interpreted as form faults, diagnoses, or
recommendations.

The raw `hip_knee_vertical_offset` is calculated at the detected bottom frame
as:

```text
average visible knee landmark y - average visible hip landmark y
```

Coordinates are MediaPipe-normalized image coordinates, so the value is
dimensionless and not dependent on pixel resolution or camera distance. It is
still view-dependent and is not a universal squat-depth score. The result
keeps it as a raw geometric measurement.

Each completed analysis also records development diagnostics:

- Metadata frame count
- Actually processed frame count
- Valid pose frame count and percentage
- Average pose confidence
- Detected repetitions
- Rep detection confidence
- Measurement confidence
- Processing time

### Squat measurement definitions

The coordinate system is MediaPipe's normalized image coordinate system:
`x=0` is the left image edge, `y=0` is the top image edge, and values are
dimensionless. Image coordinates are view-dependent; body-relative trajectories
use the median hip-to-ankle distance during the rep as a scale.

| Metric | Definition | Landmarks | Limitations |
| --- | --- | --- | --- |
| Raw hip-knee offset | Mean visible knee `y` minus mean visible hip `y` at the detected bottom | Bilateral hip and knee, with visible-side averaging | View-dependent geometric measurement; not a pass/fail depth score |
| Knee angle | Angle between hip-to-knee and ankle-to-knee vectors | Hip, knee, ankle for each visible side | 2D projected angle; missing or zero-length vectors return null |
| Hip angle | Angle between shoulder-to-hip and knee-to-hip vectors | Shoulder, hip, knee for each visible side | 2D projected angle; does not represent a 3D joint angle |
| Torso inclination | `atan2(abs(shoulder_x - hip_x), abs(shoulder_y - hip_y))` relative to vertical | Shoulder and hip midpoints, or one reliable side | Inclination is not the same as angle change and is not a technique judgment |
| Torso angle change | End torso inclination minus bottom torso inclination | Torso measurements at bottom and end | A measurement of change only; it is not interpreted as a fault |
| Hip/knee displacement | End point minus start point, divided by median hip-to-ankle body scale | Hip, knee, ankle | 2D side-view proxy; not a center-of-mass or bar path |
| Rep durations | Frame differences divided by video FPS | Detected start, bottom, and end frames | Depends on heuristic phase boundaries |
| Measurement confidence | Pose confidence × valid-frame coverage × rep confidence × bilateral visibility × 0.9 reliability factor | All required landmarks and detected reps | Reliability estimate, not technique quality and not camera calibration |

For each rep, the backend stores start, bottom, and end values for torso,
hip, and knee measurements, torso change through the ascent, and body-scale
normalized `hip_x(t)`, `hip_y(t)`, `knee_x(t)`, and `knee_y(t)` trajectories.
Missing landmarks are omitted from derived values rather than replaced with
fabricated coordinates. If only one side is reliable, that side is used where
the calculation remains meaningful and bilateral visibility lowers confidence.

Joint angles use the standard interior angle at the named joint:
`acos(dot(first - vertex, third - vertex) / (|first - vertex| * |third - vertex|))`.
Therefore, a straight standing knee or hip is approximately `180°`, a
right-angle joint is `90°`, and a more closed joint produces a smaller angle.
This is distinct from torso inclination, which is the unsigned angle between
the shoulder-to-hip vector and the vertical image axis. Torso inclination
change is a subtraction between two inclination measurements; it is not a
joint angle and is not interpreted as a technique judgment.

For development validation, create an annotated overlay without changing the
Analyze page:

```powershell
cd backend
python debug_overlay.py uploads\videos\<stored-video>.mp4 `
  --output debug\squat-overlay.mp4
```

The overlay draws visible shoulders, hips, knees, ankles, joint segments,
torso segments, rep phase, start/bottom/end boundaries, and the measured knee,
hip, and torso values on each active rep frame. It is a debugging artifact,
not a user-facing score or coaching feature.

The backend logs one concise summary per completed video. The Analyze page
shows the same diagnostics under `Analysis Quality`, including `RELIABLE`,
`LIMITED`, or `INSUFFICIENT` measurement status. These statuses describe
measurement reliability, not technique quality.

### Manual real-video validation

No known squat video fixture is included in this repository. Validate with an
actual side-view video as follows:

1. Start the backend and frontend using the commands below.
2. Open the Analyze page.
3. Select `Squat`.
4. Choose an MP4 or MOV file with the full body visible from the side.
5. Optionally select the matching training session and set.
6. Upload the video, then click `Analyze`.
7. Inspect the displayed frame counts, pose visibility, quality status,
   rep start/bottom/end frames, and raw metrics.
8. Confirm the backend log contains the concise processing summary.
9. Retrieve `GET /api/videos/{id}` and compare its stored analysis result with
   the Analyze page.

The engine applies a conservative camera-view classifier when enough bilateral
landmark geometry is available. It can identify a clear `SIDE` view; ambiguous
front/diagonal geometry and insufficient evidence remain `UNKNOWN`. A result
may therefore still show `UNKNOWN`; that state must not be treated as
equivalent to a confirmed side view. View classification is separate from
measurement confidence and does not change quality thresholds or baseline
eligibility. If pose coverage is inadequate, processing fails with an
explicit reliability message rather than returning fabricated metrics.

### Personal squat baseline

`GET /api/videos/{id}/baseline` compares a completed squat video only against
eligible squat analyses that occurred earlier than that video. Chronology
uses the session date when available, then the session training week and
context, and only falls back to upload time when training context is absent.
The current video is always excluded.

Historical candidates must be `RELIABLE` with at least 80% pose coverage, 70%
bilateral landmark visibility, 65% measurement confidence, an acceptable view,
and at least one detected repetition. Chronological filtering happens before
quality filtering, so later videos cannot become an earlier video's baseline
and insufficient-quality analyses cannot enter a reliable baseline.

Baseline values use the median and median absolute deviation (MAD), with a
median ± 2 × MAD range when enough samples exist. One or fewer previous
eligible videos produce `INSUFFICIENT_DATA`; two produce `PRELIMINARY`; and
three or more produce `ESTABLISHED`. The baseline layer reports deviations and
observed trends only; it does not interpret them as technique faults.

For development-only quality investigation, run:

```powershell
cd backend
python debug_quality.py uploads\videos\<stored-video>.mp4
```

The diagnostic reports the quality calculation inputs, left/right landmark
visibility by pair, frame counts below the visibility threshold, rep
boundaries, and rep-level measurements. Pose visibility is the proportion of
frames with usable hip and knee landmarks. Bilateral visibility is the mean
fraction of six landmark pairs whose left and right points both meet the
visibility threshold. Rep detection confidence is the mean pose confidence
across detected repetitions. Measurement confidence is:

```text
average pose confidence
× pose coverage
× rep detection confidence
× bilateral visibility
× 0.9 unknown-view factor
```

Quality status is `RELIABLE` at pose coverage ≥ 80% and measurement confidence
≥ 65%, `LIMITED` at pose coverage ≥ 55% and measurement confidence ≥ 40%, and
`INSUFFICIENT` otherwise. These are measurement-reliability thresholds, not
technique judgments.

## Architecture

```text
React/Vite
    ↓
FastAPI
    ↓
SQLAlchemy
    ↓
SQLite
```

The frontend API boundary is [src/lib/api.ts](src/lib/api.ts). History is the
first migrated page and reads sessions from the local API; the other pages
continue to use their existing mock data until their contracts are ready.

## Training data model

`TrainingSession` stores the date, training block, day, session type, status,
and notes. A block supplies the phase and week without copying those values
onto every session. `Exercise` uses a simple name plus lift type so variations
such as Competition Bench, Paused Bench, Pause Squat, and Sumo Squat remain
distinct without a large taxonomy.

Each `Set` keeps planned and actual work separately:

- Planned: weight, reps, and target RPE minimum/maximum
- Actual: weight, reps, and actual RPE minimum/maximum
- Status: planned, completed, missed, or modified
- Exercise, set number, and notes

RPE ranges are stored as two numeric bounds, so values such as `7`, `7.5`,
`7-8`, and `8-9` remain queryable. `VideoAttachment` links a stored video to a
session/set and has a one-to-one `AnalysisResult` containing the current local
measurement output.

Imported sessions also retain their source week independently of the block's
current week. Weeks 1–8 with no confirmed dates remain undated, Week 8
deload notes are preserved, Week 9 is completed, and Week 10 contains the
confirmed completed and planned/in-progress rows only.

## Backend structure

```text
backend/
  app/
    analysis/   OpenCV/MediaPipe squat measurement modules
    models/     SQLAlchemy entities and relationships
    routers/    FastAPI REST routes
    schemas/    Pydantic request/response models
    services/   Seed data service
    database.py SQLite engine and session dependency
    main.py     FastAPI application and CORS
  requirements.txt
  seed.py
```

## Included frontend

- Responsive dashboard layout with sidebar navigation and topbar
- Overview, Analyze, Training, Progress, History, and Settings pages
- Reusable dashboard components in `src/components`
- Separate typed mock data in `src/data` and domain types in `src/types`
- Static charts and demo values remain clearly separate from persisted data

## Intentionally not implemented

- Barbell detection and bar-path tracking
- Bench/deadlift analysis, velocity calculation, and coaching interpretation
- Automatic technique diagnosis, corrective exercise recommendations, or
  programming changes
- AI API integrations or programming recommendations
- Authentication, payments, cloud services, or remote storage
- Database migrations or production deployment concerns

The `backend/app/analysis/` modules define the current local measurement
boundary. The system intentionally keeps observed movement metrics separate
from future possible contributors, cues, drills, accessories, and
reassessment logic.

## Within-video rep comparison

V3.3 compares adjacent valid repetitions within the same completed video.
It reports direct metric differences for supported stored measurements such as
depth-related geometry, tempo, torso measurements, trajectories, and bilateral
differences. It does not classify definitive depth failure, diagnose causes, or
provide coaching.

Results are versioned and persisted in `within_video_comparisons`, with
idempotent updates per analysis, repetition pair, metric, and comparison
version. They are available at
`GET /api/videos/{video_id}/within-video`. Personal-baseline comparisons remain
separate from these within-video observations.

## Evidence-based coaching

V3.4 consumes V3.3 comparisons without modifying measurements, observations,
RPE, interpretation, or baseline results. Recommendations are capped to one
primary cue/drill path, use explicit evidence levels, and remain camera-view
aware. Insufficient analyses receive no actionable coaching; limited analyses
receive conservative guidance.

Coaching is available at `GET /api/videos/{video_id}/coaching`. Athlete notes
can be stored separately through
`POST /api/videos/{video_id}/coaching/user-observation`; those notes are
marked as `USER` or `MIXED` when shown with CV evidence and are never treated
as machine-confirmed measurements.

## Professional coaching prescriptions

V3.5 adds a separate, versioned professional coaching layer at
`GET /api/videos/{video_id}/professional-coaching`. It consumes persisted
V3.3 comparisons, training context, quality, camera view, and optional RPE
without changing upstream analysis. Squat depth-variation evidence can produce
one structured paused-squat intervention with explicit sets, reps, target RPE,
load percentages relative to the analyzed working load, practical kilogram
range, execution cues, progression, and numerical reassessment criteria.

The current implementation intentionally returns `NOT_IMPLEMENTED` for
unsupported exercise-specific coaching rather than applying squat rules to
bench press or deadlift. Missing 1RM data is represented explicitly; the
system does not fabricate a 1RM or unsupported biomechanical measurements.

## V4.0 athlete state and coach context

V4.0 adds a local, deterministic athlete-state layer without an LLM or
automatic programming changes. Athlete-reported daily recovery check-ins are
available through:

- `POST /api/athletes/{athlete_id}/check-ins`
- `GET /api/athletes/{athlete_id}/check-ins`
- `GET /api/athletes/{athlete_id}/check-ins/latest`
- `GET /api/athletes/{athlete_id}/recovery-summary`
- `GET /api/athletes/{athlete_id}/state`
- `GET /api/athletes/{athlete_id}/coach-context`

The state service combines existing training history, calculated e1RM
estimates (when the source set is appropriate), RPE, video quality, training
phase, recovery, pain reports, plateau signals, and relative lift trends.
Each section exposes data quality and provenance so unavailable information is
not silently inferred. Pain remains athlete-reported and is never treated as
a diagnosis. The coach context is informational only and does not change a
training session.

## V4.1 local AI Coach

V4.1 adds an optional, local-first AI Coach over the existing `CoachContext`.
It is provider-independent and uses the versioned `ai-coach-v1` prompt and
structured response contract. No cloud API key is required or exposed to the
frontend. Configure a local Ollama or OpenAI-compatible endpoint with:

```text
LIFTLAB_AI_PROVIDER=ollama
LIFTLAB_AI_MODEL=<local-model-name>
LIFTLAB_AI_BASE_URL=http://localhost:11434
LIFTLAB_AI_TIMEOUT=30
```

For `ollama`, LiftLab uses Ollama's native `/api/chat` endpoint with JSON
format enforcement, disabled thinking, and a bounded context/output budget.
Other configured providers use `/v1/chat/completions`. If these values are
not configured, chat returns `AI_COACH_UNAVAILABLE` rather than a fabricated
answer. Small local models may need a larger timeout than 30 seconds on CPU;
for example, the validated `qwen3.5:2b` setup used `LIFTLAB_AI_TIMEOUT=180`.
The Coach UI is available at `/coach`, and the API supports:

- `POST /api/athletes/{athlete_id}/coach/conversations`
- `GET /api/athletes/{athlete_id}/coach/conversations`
- `GET /api/athletes/{athlete_id}/coach/conversations/{conversation_id}`
- `POST /api/athletes/{athlete_id}/coach/messages`
- `PATCH /api/athletes/{athlete_id}/coach/decisions/{decision_id}`

Responses separate facts, athlete-reported information, calculated values,
hypotheses, missing information, limitations, and recommendations. The Coach
can query only named read-only tools; tool names, arguments, and result
summaries are retained with the assistant message. Programming proposals are
deterministically validated and remain `PROPOSED` or `REJECTED`; approval
updates status only and never mutates a training session automatically.
Current V4.1 tool selection is deterministic keyword-based relevance routing.
It records the complete selected-tool trace, while the model prompt receives a
focused, non-duplicated context view. True model-driven tool calling remains a
future milestone.

## Recommended next step

Add a local processing-job worker only if synchronous processing becomes too
slow, then validate the measurement engine on representative side-view squat
videos before adding bar tracking or any interpretation layer.
## RPE analysis

LiftLab keeps three effort concepts separate:

- **Target RPE** is the planned program prescription stored on the training set.
- **Reported RPE** is the athlete-provided value stored as the set's actual RPE.
- **Estimated RPE** is an evidence-bounded result derived from stored analysis measurements and training context.

The current squat analyzer uses valid-rep duration changes, ascent-time changes,
movement consistency, analysis quality, and the programmed target as context. It
does not claim to measure physiological effort, does not infer exact RPE from
video alone, and does not invent bar velocity. `INSUFFICIENT` analyses never
receive a numeric estimate. `LIMITED` analyses may receive a wider, low-confidence
range. Bench and deadlift return unavailable until their exercise-specific
evidence is implemented.

RPE results are available at `GET /api/videos/{video_id}/rpe`. Reported RPE can
be saved through the existing `PATCH /api/sets/{set_id}` endpoint using
`actual_rpe_min` and `actual_rpe_max`. Historical aggregation uses only real
stored values; it does not fabricate missing reported or estimated RPE.

## Personal interpretation

The V3.2 interpretation layer is a separate, versioned layer over stored
observations, the existing median/MAD personal baseline, persisted RPE evidence,
and training context. It describes whether an observation is within or different
from the athlete's own pattern; it does not diagnose a cause or provide coaching.
Unavailable baselines and insufficient-quality analyses produce explicit
limitations and no meaningful personal-deviation conclusion.

Completed analyses also persist one `RPEEstimation` row per
`analysis_result_id` and estimator version. Reprocessing the same analysis
updates that row rather than creating a duplicate. Unavailable estimates are
persisted with null numeric bounds and their explicit evidence limitation.

