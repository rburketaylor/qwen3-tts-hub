#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${PROJECT_ROOT}"

if ! command -v uv >/dev/null 2>&1; then
  echo "uv is required but was not found in PATH."
  exit 1
fi

if [ ! -x "${PROJECT_ROOT}/.venv/bin/python" ]; then
  echo "Local virtual environment not found at .venv."
  echo "Run ./scripts/setup_env.sh first."
  exit 1
fi

PY="${PROJECT_ROOT}/.venv/bin/python"

# Build tooling (flash-attn builds CUDA extensions).
if ! command -v ninja >/dev/null 2>&1; then
  echo "Missing build tool 'ninja'. Install it outside this repo first:"
  echo "  sudo pacman -S --needed ninja"
  exit 1
fi

# If CUDA is installed in /opt/cuda (common on Arch/CachyOS), point build tools at it.
if [ -x /opt/cuda/bin/nvcc ]; then
  export CUDA_HOME="${CUDA_HOME:-/opt/cuda}"
  export PATH="${CUDA_HOME}/bin:${PATH}"
fi

# flash-attn builds CUDA extensions and PyTorch checks that nvcc's CUDA version matches torch's.
TORCH_CUDA="$("${PY}" -c "import torch; print(torch.version.cuda or '')")"
if command -v nvcc >/dev/null 2>&1 && [ -n "${TORCH_CUDA}" ]; then
  NVCC_CUDA="$(nvcc --version 2>/dev/null | sed -n 's/.*release \\([0-9]*\\.[0-9]*\\).*/\\1/p' | tail -n 1)"
  if [ -n "${NVCC_CUDA}" ] && [ "${NVCC_CUDA}" != "${TORCH_CUDA}" ]; then
    echo "CUDA mismatch: nvcc=${NVCC_CUDA} torch=${TORCH_CUDA}"
    echo "Fix: install CUDA Toolkit ${TORCH_CUDA} and point CUDA_HOME to it when building."
    echo "Example:"
    echo "  CUDA_HOME=\"$HOME/cuda-${TORCH_CUDA}\" PATH=\"$HOME/cuda-${TORCH_CUDA}/bin:$PATH\" make install-flash-attn"
    exit 1
  fi
fi

# RTX 3090 = SM 8.6. Limits compilation scope and speeds builds.
export TORCH_CUDA_ARCH_LIST="${TORCH_CUDA_ARCH_LIST:-8.6}"
export MAX_JOBS="${MAX_JOBS:-$(nproc)}"

# Force local compilation (avoids setup.py downloading a mismatched prebuilt wheel).
export FLASH_ATTENTION_FORCE_BUILD="${FLASH_ATTENTION_FORCE_BUILD:-TRUE}"
# Do not force the CXX11 ABI unless you *know* your torch was built with it.
export FLASH_ATTENTION_FORCE_CXX11_ABI="${FLASH_ATTENTION_FORCE_CXX11_ABI:-FALSE}"

FLASH_ATTN_VERSION="${FLASH_ATTN_VERSION:-}"
SPEC="flash-attn"
if [ -n "${FLASH_ATTN_VERSION}" ]; then
  SPEC="flash-attn==${FLASH_ATTN_VERSION}"
fi

echo "Rebuilding ${SPEC} from source against the installed torch (no deps)"
"${PY}" -m pip uninstall -y flash-attn >/dev/null 2>&1 || true

# Ensure build tooling is present inside the venv.
"${PY}" -m pip install -U pip setuptools wheel >/dev/null

# Force a true source build and avoid cached wheels.
"${PY}" -c "import torch; print('torch', torch.__version__, 'cuda', torch.version.cuda, 'cxx11abi', getattr(torch._C, '_GLIBCXX_USE_CXX11_ABI', None))"
"${PY}" -c "import os; print('FLASH_ATTENTION_FORCE_BUILD', os.getenv('FLASH_ATTENTION_FORCE_BUILD')); print('FLASH_ATTENTION_FORCE_CXX11_ABI', os.getenv('FLASH_ATTENTION_FORCE_CXX11_ABI'))"
"${PY}" -m pip install -v \
  --no-build-isolation \
  --no-deps \
  --no-cache-dir \
  --no-binary=:all: \
  --force-reinstall \
  "${SPEC}"

echo "Validating flash-attn import"
"${PY}" - <<'PY'
import flash_attn
print("flash-attn_import_ok", True, getattr(flash_attn, "__version__", None))
PY
