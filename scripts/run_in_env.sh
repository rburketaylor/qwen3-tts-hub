#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if [ ! -x "${PROJECT_ROOT}/.venv/bin/python" ]; then
  echo "Local virtual environment not found at .venv."
  echo "Run ./scripts/setup_env.sh first."
  exit 1
fi

export UV_CACHE_DIR="${PROJECT_ROOT}/.cache/uv"
export HF_HOME="${PROJECT_ROOT}/.cache/huggingface"
export HUGGINGFACE_HUB_CACHE="${HF_HOME}/hub"
export TORCH_HOME="${PROJECT_ROOT}/.cache/torch"
export XDG_CACHE_HOME="${PROJECT_ROOT}/.cache/xdg"
export QWEN_TTS_OUTPUT_DIR="${PROJECT_ROOT}/outputs"
export QWEN_TTS_MODEL_DIR="${PROJECT_ROOT}/models"
mkdir -p "${UV_CACHE_DIR}" "${HF_HOME}" "${TORCH_HOME}" "${XDG_CACHE_HOME}" "${QWEN_TTS_OUTPUT_DIR}" "${QWEN_TTS_MODEL_DIR}"

export PATH="${PROJECT_ROOT}/.venv/bin:${PATH}"
cd "${PROJECT_ROOT}"

if [ "$#" -eq 0 ]; then
  exec "${PROJECT_ROOT}/.venv/bin/python" scripts/qwen_tts_hub.py --help
fi

exec "$@"
