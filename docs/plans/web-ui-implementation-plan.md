# Web UI Implementation Plan (Execution-Ready)

## Purpose
Build a local web UI for this repository so a user can run the existing Qwen3-TTS workflows (`probe`, `download`, `list-speakers`, `custom`, `design`, `clone`, `benchmark`) without typing CLI commands.

Visual design is intentionally not specified. The implementing agent can choose the style.

## Audience
This plan is written for a less capable implementation agent. Follow steps in order. Do not skip validation checkpoints.

## Project Facts You Must Respect
- Python CLI already exists at `scripts/qwen_tts_hub.py`.
- Environment wrapper already exists at `scripts/run_in_env.sh`.
- Output files are written to `outputs/`.
- Model snapshots are in `models/`.
- Runtime requires local `.venv` and SoX for clone flow.
- Existing dependency set is in `requirements.txt`.

## Target End State
After implementation, one command starts a local web app. The user can:
1. See system/probe status.
2. Generate audio for Custom Voice, Voice Design, and Voice Clone.
3. List available built-in speakers.
4. Download model snapshots.
5. Run benchmark and view summary metrics.
6. Browse and play generated audio files in `outputs/`.

## Architecture (Use This)
- Backend: FastAPI service in Python.
- Frontend: React + TypeScript (Vite).
- Integration pattern: Backend calls existing CLI commands via `scripts/run_in_env.sh` using `subprocess`.
- Reason: avoids re-implementing model logic and keeps behavior aligned with proven CLI paths.

## File/Folder Plan
Create these paths:
- `web/README.md`
- `web/backend/app.py`
- `web/backend/schemas.py`
- `web/backend/runner.py`
- `web/backend/files.py`
- `web/backend/requirements-web.txt`
- `web/frontend/package.json`
- `web/frontend/vite.config.ts`
- `web/frontend/src/main.tsx`
- `web/frontend/src/App.tsx`
- `web/frontend/src/api.ts`
- `web/frontend/src/types.ts`
- `web/frontend/src/components/` (page sections/forms/player/list components)
- `web/frontend/src/styles.css`

Do not modify the existing CLI behavior unless absolutely required.

## Backend API Contract
Implement exactly these endpoints first.

### 1) Health
- `GET /api/health`
- Response fields:
  - `ok` (bool)
  - `project_root` (string)
  - `venv_present` (bool)
  - `sox_present` (bool)

### 2) Probe
- `POST /api/probe`
- Runs:
  - `./scripts/run_in_env.sh python scripts/qwen_tts_hub.py probe`
- Response fields:
  - `ok` (bool)
  - `stdout` (string)
  - `parsed` (object with best-effort key/value parsing)

### 3) List Speakers
- `POST /api/speakers`
- Body:
  - `model` (optional string; default `models/Qwen3-TTS-12Hz-1.7B-CustomVoice`)
- Runs `list-speakers`.
- Response:
  - `ok` (bool)
  - `speakers` (string array)
  - `stdout` (string)

### 4) Download Model
- `POST /api/download`
- Body:
  - `model` (required string)
  - `local_dir` (optional string)
  - `revision` (optional string)
  - `allow_pattern` (optional string array)
- Runs `download`.
- Response:
  - `ok` (bool)
  - `stdout` (string)

### 5) Generate Custom
- `POST /api/generate/custom`
- Body:
  - `model` (optional string)
  - `text` (required string)
  - `language` (optional string, default `English`)
  - `speaker` (optional string, default `serena`)
  - `instruct` (optional string)
  - `dtype` (optional enum: `bf16|fp16|fp32`, default `bf16`)
  - `device` (optional string, default `auto`)
  - `attn_implementation` (optional enum: `auto|flash_attention_2|sdpa|eager|none`, default `auto`)
  - `max_new_tokens` (optional int, default `2048`)
  - `output` (optional string; if empty, backend lets CLI auto-name)
- Response:
  - `ok` (bool)
  - `output_path` (string if parseable)
  - `metrics` (object with inference/audio/realtime/memory if parseable)
  - `stdout` (string)

### 6) Generate Design
- `POST /api/generate/design`
- Same fields as custom, but require `instruct`.
- Response same shape as custom.

### 7) Generate Clone
- `POST /api/generate/clone` (multipart form-data)
- Fields:
  - `text` (required)
  - `reference_audio_file` (required file upload)
  - `reference_text` (optional)
  - optional shared model/runtime fields from custom
- Backend behavior:
  - Save upload to temporary file in `outputs/tmp_uploads/`.
  - Pass saved path to CLI `--reference-audio`.
  - Delete temp file after command completes.
- Response same shape as custom.

### 8) Benchmark
- `POST /api/benchmark`
- Body:
  - `text` (required)
  - `model` (optional)
  - `speaker` (optional)
  - `language` (optional)
  - `instruct` (optional)
  - `runs` (optional int, default `5`)
  - `warmup` (optional int, default `1`)
  - shared runtime fields from custom
- Backend should auto-create summary path in `outputs/benchmark-summary.json` unless user supplies one.
- Response:
  - `ok` (bool)
  - `summary` (parsed json object if present)
  - `stdout` (string)

### 9) List Output Audio
- `GET /api/outputs`
- Response:
  - `ok` (bool)
  - `files` array of objects:
    - `name`
    - `path`
    - `size_bytes`
    - `modified_epoch`
    - `url` (`/api/outputs/{name}`)

### 10) Stream Output Audio
- `GET /api/outputs/{name}`
- Return file as audio stream with range request support if possible.
- Restrict to files under `outputs/` and prevent path traversal.

## CLI Runner Rules (Critical)
In `web/backend/runner.py`:
1. Always execute from repo root.
2. Always invoke through `./scripts/run_in_env.sh`.
3. Build argument arrays; never shell-concatenate user strings.
4. Use timeout per request (default 20 minutes for generation/download, 30 minutes benchmark).
5. Capture combined stdout/stderr.
6. Return structured result: `exit_code`, `stdout`, `duration_sec`.

## Frontend Feature Plan
Implement pages/sections in one-screen app (tabs or accordion both acceptable):
1. System Status
2. Model Download
3. Speakers
4. Generate Custom
5. Generate Design
6. Generate Clone
7. Benchmark
8. Outputs Library

Each generation section must include:
- Inputs matching backend schema.
- Busy/loading state while request is running.
- Clear error box on failure.
- Success result area with:
  - Parsed metrics
  - Raw logs (collapsible)
  - Audio player if output path was produced

Outputs Library must:
- Refresh list button.
- Inline audio preview (`<audio controls>`).
- Copyable filename/path.

## State Management Requirements
- Keep forms controlled (React state).
- Keep one shared API client module (`src/api.ts`).
- Normalize responses so UI can always render:
  - `idle`, `loading`, `success`, `error`.
- Do not block whole app while one section runs.

## Error Handling Requirements
Map failures into user-readable messages:
- `.venv` missing.
- SoX missing (especially clone path).
- CLI non-zero exit with output.
- Timeout.
- Invalid upload (missing/empty file).
- Parse failures for metrics/json (show raw logs anyway).

## Security/Safety Requirements
- Sanitize filename inputs in `/api/outputs/{name}`.
- Enforce max upload size for clone reference audio (example 25 MB).
- Reject unsupported file types for uploads (`wav`, `mp3`, `flac`, `m4a`, `ogg`).
- Disable CORS by default except localhost frontend origin.

## Validation Checklist (Must Pass)
Run these steps after implementation.

### Backend checks
1. Start backend:
   - `./scripts/run_in_env.sh python -m uvicorn web.backend.app:app --reload --port 8000`
2. Confirm health:
   - `curl -s http://localhost:8000/api/health`
3. Confirm outputs list:
   - `curl -s http://localhost:8000/api/outputs`

### Frontend checks
1. Start frontend:
   - `cd web/frontend && npm install && npm run dev`
2. Open UI and verify:
   - Probe action returns output.
   - Speakers action returns non-empty array (if model exists).
   - Custom generation writes a `.wav` under `outputs/`.
   - Generated file appears in Outputs Library and plays.

### Manual smoke scenario
1. Run Custom generation with `prompts/custom_smoke.txt` text.
2. Run Design generation with `prompts/design_smoke.txt` text + instruction.
3. If `samples/reference.wav` exists, run Clone generation.
4. Run Benchmark with 2 runs, 1 warmup.

## Suggested Implementation Order
1. Create backend scaffolding and runner.
2. Implement `health`, `probe`, `outputs` endpoints.
3. Implement generation endpoints.
4. Implement frontend scaffolding and API client.
5. Implement sections in order: status -> custom -> outputs -> remaining flows.
6. Add polish, loading states, error surfaces.
7. Run validation checklist.
8. Update `web/README.md` with startup instructions.

## Non-Goals (Do Not Add Now)
- Authentication.
- Multi-user job queue.
- Cloud deployment.
- Database persistence.
- Real-time websocket progress streaming.

## Definition of Done
All are true:
1. User can complete all listed workflows from browser.
2. Generated audio is playable in UI.
3. Errors are understandable without reading terminal logs.
4. No path traversal vulnerability in file-serving endpoint.
5. `web/README.md` contains exact startup commands and known limitations.

