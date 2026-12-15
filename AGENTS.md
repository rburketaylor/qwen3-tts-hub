# Repository Guidelines

## Project Structure & Module Organization

- `scripts/`: environment setup and the main CLI entrypoint (`scripts/qwen_tts_hub.py`).
- `prompts/`: smoke-test text inputs used by CLI/benchmarks.
- `samples/`: local reference inputs (for voice clone, add `samples/reference.wav`).
- `outputs/`: generated audio and benchmark summaries (treated as local artifacts).
- `models/`: optional local HuggingFace snapshots (large; kept inside repo on purpose).
- `web/backend/`: FastAPI API server wrapping the CLI (`web/backend/app.py`).
- `web/frontend/`: Vite + React + TypeScript UI (`web/frontend/src/`).
- `.venv/` and `.cache/`: local-only environment + caches (kept inside the repo).

## Build, Test, and Development Commands

- `make setup`: creates `.venv` and installs dependencies via `uv` (GPU PyTorch + `requirements.txt`).
- `make probe`: verifies GPU/runtime state via the CLI.
- `make smoke-custom`, `make smoke-design`, `make smoke-clone`: end-to-end generation checks (clone requires `samples/reference.wav` and SoX).
- `make benchmark`: runs performance benchmark and writes `outputs/benchmark-summary.json`.
- Web backend: `./scripts/run_in_env.sh python -m uvicorn web.backend.app:app --reload --port 8000`
- Web frontend: `cd web/frontend && npm install && npm run dev` (build: `npm run build`).

## Coding Style & Naming Conventions

- Python: 4-space indentation, keep changes compatible with `./scripts/run_in_env.sh` (assumes `.venv/bin/python`).
- Bash: keep `set -euo pipefail`; prefer small, explicit helpers under `scripts/`.
- Frontend: `.tsx` for React components (`App.tsx`), `.ts` for helpers (`api.ts`, `types.ts`).
- Naming: Python modules `snake_case.py`; TypeScript functions/vars `camelCase`, components `PascalCase`.

## Testing Guidelines

There is no dedicated unit-test suite in this repo. Treat `make probe` and the smoke targets as the primary regression checks, and use `make benchmark` when changing performance-sensitive paths (dtype/attention/IO).

## Commit & Pull Request Guidelines

This checkout does not include a `.git` directory, so commit-message conventions cannot be inferred here. If you use git for this repo, keep commits small and imperative (optionally `feat:`, `fix:`, `chore:`).

For PRs, include:
- Hardware/runtime notes (GPU, `--dtype`, attention implementation).
- The exact commands run (for example `make probe` + a smoke target).
- Avoid committing large binaries (`models/`, `.cache/`, and most of `outputs/`); prefer attaching sample WAVs and `outputs/benchmark-summary.json` as PR artifacts.

## Configuration & Safety Notes

- Start from `.env.example` for local overrides (paths/caches, `TORCH_INDEX_URL`, `INSTALL_FLASH_ATTN`).
- Do not commit personal or proprietary audio; keep `samples/reference.wav` local.
