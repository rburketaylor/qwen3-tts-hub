# Qwen3-TTS Web UI

A local web interface for running Qwen3-TTS workflows without CLI commands.

## Prerequisites

- Python virtual environment at `.venv` with web dependencies installed (run `./scripts/setup_env.sh`)
- SoX installed (required for voice clone functionality)
- Node.js and npm (for frontend)

## Startup

### 1. Start the Backend

```bash
./scripts/run_in_env.sh python -m uvicorn web.backend.app:app --reload --port 8001
```

The backend is available at `http://localhost:8001` (the frontend targets this
port in `web/frontend/src/api.ts` and `App.tsx`).

### 2. Start the Frontend

```bash
cd web/frontend
npm install
npm run dev
```

The frontend will be available at `http://localhost:5173`

## Features

- **System Status**: Check environment (venv, SoX) and run probe
- **Model Download**: Download model snapshots from HuggingFace
- **Speakers**: List available built-in speakers
- **Custom Voice**: Generate audio with custom voice model
- **Voice Design**: Generate audio with voice design model (requires instruction)
- **Voice Clone**: Clone a voice from reference audio
- **Benchmark**: Run performance benchmarks
- **Outputs**: Browse and play generated audio files

## Local Model Snapshots

If a matching snapshot directory exists under `models/` (for example
`models/Qwen3-TTS-12Hz-1.7B-CustomVoice`), the backend passes that local path to
the CLI instead of the HuggingFace repo id, so generation works offline. Model
downloads still fetch from HuggingFace into `models/`.

## Tests

```bash
# From repo root, with .venv active or installed backend deps plus pytest/httpx
python -m pytest web/backend/tests -q
```

## Known Limitations

- Voice clone requires SoX to be installed on the system
- Large model downloads may take significant time
- Benchmark runs can take several minutes depending on hardware
- All generation operations are synchronous (no progress streaming)

## API Endpoints

- `GET /api/health` - Health check
- `POST /api/probe` - Run system probe
- `POST /api/speakers` - List speakers
- `POST /api/download` - Download model
- `POST /api/generate/custom` - Custom voice generation
- `POST /api/generate/design` - Voice design generation
- `POST /api/generate/clone` - Voice clone generation (multipart; optional `model` field)
- `POST /api/benchmark` - Run benchmark
- `GET /api/outputs` - List output files
- `GET /api/outputs/{path}` - Stream output audio file
