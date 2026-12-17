#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${PROJECT_ROOT}"

export UV_CACHE_DIR="${PROJECT_ROOT}/.cache/uv"
export HF_HOME="${PROJECT_ROOT}/.cache/huggingface"
export HUGGINGFACE_HUB_CACHE="${HF_HOME}/hub"
export TORCH_HOME="${PROJECT_ROOT}/.cache/torch"
export XDG_CACHE_HOME="${PROJECT_ROOT}/.cache/xdg"
mkdir -p "${UV_CACHE_DIR}" "${HF_HOME}" "${TORCH_HOME}" "${XDG_CACHE_HOME}" "${PROJECT_ROOT}/models" "${PROJECT_ROOT}/outputs"

if ! command -v uv >/dev/null 2>&1; then
  echo "uv is required but was not found in PATH."
  echo "Install it first: https://docs.astral.sh/uv/getting-started/installation/"
  exit 1
fi

PYTHON_BIN="${PYTHON_BIN:-python3.12}"
if ! command -v "${PYTHON_BIN}" >/dev/null 2>&1 && [ ! -x "${PYTHON_BIN}" ]; then
  if command -v pyenv >/dev/null 2>&1; then
    PYENV_312="$(pyenv versions --bare | awk '/^3\.12\./ {print; exit}')"
    if [ -n "${PYENV_312}" ] && [ -x "${HOME}/.pyenv/versions/${PYENV_312}/bin/python3.12" ]; then
      PYTHON_BIN="${HOME}/.pyenv/versions/${PYENV_312}/bin/python3.12"
      echo "Using pyenv Python 3.12 at ${PYTHON_BIN}"
    fi
  fi
fi
if ! command -v "${PYTHON_BIN}" >/dev/null 2>&1 && [ ! -x "${PYTHON_BIN}" ]; then
  echo "Python interpreter '${PYTHON_BIN}' was not found."
  echo "Set PYTHON_BIN to an existing Python 3.12 binary and rerun."
  exit 1
fi

if ! command -v sox >/dev/null 2>&1; then
  echo "WARNING: 'sox' binary is missing."
  echo "Qwen3-TTS requires SoX at runtime. Install it outside this repo, then rerun smoke tests."
  echo "Arch/CachyOS: sudo pacman -S --needed sox"
  echo "macOS: brew install sox"
fi

if [ ! -d "${PROJECT_ROOT}/.venv" ]; then
  echo "Creating local virtual environment at .venv using ${PYTHON_BIN}"
  uv venv --python "${PYTHON_BIN}" "${PROJECT_ROOT}/.venv"
fi

echo "Installing GPU-enabled PyTorch + torchaudio"
TORCH_INDEX_URL="${TORCH_INDEX_URL:-https://download.pytorch.org/whl/cu128}"
uv pip install --python "${PROJECT_ROOT}/.venv/bin/python" --upgrade pip setuptools wheel
uv pip install --python "${PROJECT_ROOT}/.venv/bin/python" --index-url "${TORCH_INDEX_URL}" torch torchaudio

echo "Installing qwen-tts dependencies"
uv pip install --python "${PROJECT_ROOT}/.venv/bin/python" -r "${PROJECT_ROOT}/requirements.txt"

echo "Installing web backend dependencies"
uv pip install --python "${PROJECT_ROOT}/.venv/bin/python" -r "${PROJECT_ROOT}/web/backend/requirements-web.txt"

INSTALL_FLASH_ATTN="${INSTALL_FLASH_ATTN:-1}"
if [ "${INSTALL_FLASH_ATTN}" = "1" ]; then
  echo "Installing optional flash-attn (best performance on RTX 3090)"
  if ! "${PROJECT_ROOT}/scripts/install_flash_attn.sh"; then
    echo "flash-attn install failed. Falling back to SDPA/eager attention is supported."
  fi
fi

cat <<'EOF'
Environment setup complete.
Run commands through:
  ./scripts/run_in_env.sh python scripts/qwen_tts_hub.py probe
EOF
