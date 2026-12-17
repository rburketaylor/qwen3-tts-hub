# Qwen3-TTS Hub (RTX 3090, 24GB)

This folder is set up as a self-contained hub for running and testing the latest released Qwen3-TTS 1.7B models:

- `Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice`
- `Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign`
- `Qwen/Qwen3-TTS-12Hz-1.7B-Base` (for voice cloning)

All caches, model downloads, environment files, and outputs stay inside this repo.

## Layout

- `scripts/setup_env.sh`: creates `.venv`, installs dependencies
- `scripts/run_in_env.sh`: runs commands with local cache/env settings
- `scripts/qwen_tts_hub.py`: CLI for probe, generation, and benchmarking
- `prompts/`: smoke-test prompt text
- `samples/reference.txt`: sample reference transcript for clone tests
- `outputs/`: generated audio + benchmark outputs
- `models/`: optional local model snapshots

## 1) Setup

```bash
cd /path/to/qwen3-tts-hub
chmod +x scripts/setup_env.sh scripts/run_in_env.sh
./scripts/setup_env.sh
```

Install SoX once on the host (required by `qwen-tts` runtime, and enforced for voice clone):

```bash
# Arch/CachyOS
sudo pacman -S --needed sox
```

Optional env vars:

- `PYTHON_BIN=python3.12` (default)
- `TORCH_INDEX_URL=https://download.pytorch.org/whl/cu128` (default CUDA wheel index)
- `INSTALL_FLASH_ATTN=1` (default; set `0` to skip)

You can copy values from `.env.example` into your shell if you want to override defaults.

## 2) Check GPU + package state

```bash
./scripts/run_in_env.sh python scripts/qwen_tts_hub.py probe
```

## 3) Run generation tests

Optional explicit model download:

```bash
./scripts/run_in_env.sh python scripts/qwen_tts_hub.py download \
  --model Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice
```

Then point any command at that local snapshot:

```bash
./scripts/run_in_env.sh python scripts/qwen_tts_hub.py custom \
  --model models/Qwen3-TTS-12Hz-1.7B-CustomVoice \
  --text "Local snapshot test."
```

Custom voice:

```bash
./scripts/run_in_env.sh python scripts/qwen_tts_hub.py custom \
  --text "$(cat prompts/custom_smoke.txt)" \
  --speaker serena \
  --output outputs/custom-smoke.wav
```

Voice design:

```bash
./scripts/run_in_env.sh python scripts/qwen_tts_hub.py design \
  --text "$(cat prompts/design_smoke.txt)" \
  --instruct "Middle-aged male with a calm voice, speaking slowly and clearly." \
  --output outputs/design-smoke.wav
```

Voice clone (expects a local audio file):

`samples/reference.wav` is not tracked (see `.gitignore`). Provide any short WAV
recording of speech — for example, copy a generated clip from `outputs/` or
record one yourself — before running clone:

```bash
cp outputs/custom-smoke.wav samples/reference.wav
./scripts/run_in_env.sh python scripts/qwen_tts_hub.py clone \
  --text "$(cat prompts/clone_smoke.txt)" \
  --reference-audio samples/reference.wav \
  --reference-text "$(cat samples/reference.txt)" \
  --output outputs/clone-smoke.wav
```

Adjust `--reference-text` (or omit it) to match the transcript of the reference
clip you provide.

## 4) Benchmark

```bash
./scripts/run_in_env.sh python scripts/qwen_tts_hub.py benchmark \
  --text "$(cat prompts/custom_smoke.txt)" \
  --speaker Chelsie \
  --runs 5 \
  --warmup 1 \
  --summary-json outputs/benchmark-summary.json \
  --save-last-audio outputs/benchmark-last.wav
```

## Make Targets

The `speakers`, `smoke-*`, and `benchmark` targets expect local model snapshots
under `models/`. Run the relevant download targets first (`make download-custom`,
`make download-design`, and `make download-clone`); `make smoke-clone` also
requires `samples/reference.wav` as described above.

```bash
make setup
make install-flash-attn
make probe
make download-custom
make download-design
make download-clone
make speakers
make smoke-custom
make smoke-design
make smoke-clone
make benchmark
```

## 3090 Guidance

- Start with `--dtype bf16` (default).
- `--attn-implementation auto` (default) uses `flash_attention_2` when `flash-attn` is importable; otherwise falls back to `sdpa`.
- If `flash-attn` fails to install or run, switch to `--attn-implementation sdpa`.

Example fallback command:

```bash
./scripts/run_in_env.sh python scripts/qwen_tts_hub.py custom \
  --attn-implementation sdpa \
  --text "SDPA fallback test on RTX 3090."
```
