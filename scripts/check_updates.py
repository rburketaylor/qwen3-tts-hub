#!/usr/bin/env python3
from __future__ import annotations

import argparse
import html
import importlib.metadata
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import urllib.request
from dataclasses import dataclass
from typing import Any, Optional


PYPI_JSON = "https://pypi.org/pypi/{name}/json"
PYTORCH_INDEX = "https://download.pytorch.org/whl/{cuda_tag}/"
GITHUB_RELEASES_LATEST = "https://api.github.com/repos/Dao-AILab/flash-attention/releases/latest"
GITHUB_RELEASE_BY_TAG = "https://api.github.com/repos/Dao-AILab/flash-attention/releases/tags/{tag}"


def run(cmd: list[str]) -> tuple[int, str]:
    try:
        proc = subprocess.run(cmd, check=False, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        return proc.returncode, proc.stdout.strip()
    except FileNotFoundError:
        return 127, ""


def installed_version(name: str) -> Optional[str]:
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return None


def fetch_json(url: str, timeout_s: float = 15.0, headers: Optional[dict[str, str]] = None) -> Any:
    req = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:
        data = resp.read()
    return json.loads(data.decode("utf-8"))


def fetch_text(url: str, timeout_s: float = 15.0, headers: Optional[dict[str, str]] = None) -> str:
    req = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:
        data = resp.read()
    # PyTorch indexes are plain HTML.
    return data.decode("utf-8", errors="replace")


def normalize_version(s: str) -> tuple[int, ...]:
    # Minimal comparer: "2.9.1" -> (2, 9, 1). Ignores local "+cu128".
    s = s.split("+", 1)[0]
    parts = re.split(r"[._-]", s)
    out: list[int] = []
    for p in parts:
        if p.isdigit():
            out.append(int(p))
        else:
            # Stop at non-numeric segments.
            break
    return tuple(out) if out else (0,)


@dataclass
class TorchInfo:
    version: Optional[str]
    cuda: Optional[str]
    cxx11_abi: Optional[bool]


def get_torch_info() -> TorchInfo:
    try:
        import torch  # type: ignore

        return TorchInfo(
            version=str(torch.__version__),
            cuda=str(getattr(torch.version, "cuda", None)) if getattr(torch.version, "cuda", None) else None,
            cxx11_abi=bool(getattr(torch._C, "_GLIBCXX_USE_CXX11_ABI", False)),
        )
    except Exception:
        return TorchInfo(version=None, cuda=None, cxx11_abi=None)


def nvcc_cuda_version() -> Optional[str]:
    rc, out = run(["nvcc", "--version"])
    if rc != 0 or not out:
        return None
    # "Cuda compilation tools, release 13.1, V13.1.115"
    m = re.search(r"release\s+([0-9]+\.[0-9]+)", out)
    return m.group(1) if m else None


def nvidia_smi_info() -> dict[str, Any]:
    rc, out = run(["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"])
    if rc != 0 or not out:
        return {}
    parts = [p.strip() for p in out.split(",")]
    if len(parts) < 3:
        return {"raw": out}
    return {"name": parts[0], "memory_total": parts[1], "driver_version": parts[2]}


def pypi_latest(name: str) -> Optional[str]:
    data = fetch_json(PYPI_JSON.format(name=name))
    # "info.version" is the latest published.
    return data.get("info", {}).get("version")


def pytorch_latest_wheel(cuda_tag: str, name: str, py_tag: str, platform_hint: str) -> Optional[str]:
    # Example filename: torch-2.9.1+cu128-cp312-cp312-manylinux_2_28_x86_64.whl
    index_url = PYTORCH_INDEX.format(cuda_tag=cuda_tag)
    text = fetch_text(index_url)
    # Ensure HTML entities don't break matching.
    text = html.unescape(text)
    pat = re.compile(
        rf"{re.escape(name)}-([0-9]+(?:\\.[0-9]+)+)\\+{re.escape(cuda_tag)}-{py_tag}-{py_tag}-({platform_hint}[^\"<>\\s]*)\\.whl"
    )
    versions: list[str] = []
    for m in pat.finditer(text):
        versions.append(m.group(1))
    if not versions:
        return None
    versions.sort(key=normalize_version)
    return versions[-1]


@dataclass
class FlashAttnWheelNeedle:
    flash_attn_version: str
    cuda_tag: str  # "cu12"
    torch_major_minor: str  # "2.9"
    cxx11abi: str  # "TRUE"/"FALSE"
    py_tag: str  # "cp312"


def expected_flash_attn_wheel_name(needle: FlashAttnWheelNeedle) -> str:
    # flash_attn-{ver}+cu12torch2.6cxx11abiFALSE-cp312-cp312-linux_x86_64.whl
    torch_mm = needle.torch_major_minor
    return f"flash_attn-{needle.flash_attn_version}+{needle.cuda_tag}torch{torch_mm}cxx11abi{needle.cxx11abi}-{needle.py_tag}-{needle.py_tag}-linux_x86_64.whl"


def flash_attn_latest_release() -> dict[str, Any]:
    headers = {}
    token = os.getenv("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    headers["Accept"] = "application/vnd.github+json"
    return fetch_json(GITHUB_RELEASES_LATEST, headers=headers)


def flash_attn_release_assets(tag: str) -> list[str]:
    headers = {}
    token = os.getenv("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    headers["Accept"] = "application/vnd.github+json"
    data = fetch_json(GITHUB_RELEASE_BY_TAG.format(tag=tag), headers=headers)
    assets = data.get("assets", [])
    out: list[str] = []
    for a in assets:
        name = a.get("name")
        if isinstance(name, str):
            out.append(name)
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description="Check installed vs latest versions for the Qwen3-TTS hub")
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON only")
    args = parser.parse_args()

    py_tag = f"cp{sys.version_info.major}{sys.version_info.minor}"
    platform_hint = "manylinux"

    torch_info = get_torch_info()
    nvcc_ver = nvcc_cuda_version()
    smi = nvidia_smi_info()

    report: dict[str, Any] = {
        "system": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "sox": shutil.which("sox") or None,
            "nvcc_cuda": nvcc_ver,
            "nvidia_smi": smi or None,
        },
        "installed": {
            "torch": torch_info.version,
            "torch_cuda": torch_info.cuda,
            "torch_cxx11abi": torch_info.cxx11_abi,
            "torchaudio": installed_version("torchaudio"),
            "qwen-tts": installed_version("qwen-tts"),
            "flash-attn": installed_version("flash-attn"),
        },
        "latest": {},
        "notes": [],
    }

    # Online checks (best effort).
    latest: dict[str, Any] = {}
    errors: list[str] = []
    for pkg in ("qwen-tts", "huggingface_hub", "soundfile", "psutil"):
        try:
            latest[pkg] = pypi_latest(pkg)
        except Exception as exc:
            errors.append(f"pypi:{pkg}:{exc}")

    # PyTorch wheel indexes for common CUDA tags.
    for cuda_tag in ("cu124", "cu128"):
        try:
            latest[f"torch_{cuda_tag}"] = pytorch_latest_wheel(cuda_tag, "torch", py_tag, platform_hint)
            latest[f"torchaudio_{cuda_tag}"] = pytorch_latest_wheel(cuda_tag, "torchaudio", py_tag, platform_hint)
        except Exception as exc:
            errors.append(f"pytorch:{cuda_tag}:{exc}")

    # flash-attn release assets and wheel availability check for the installed torch/cuda.
    try:
        rel = flash_attn_latest_release()
        tag = str(rel.get("tag_name") or "")
        latest["flash-attn_release_tag"] = tag or None
        if tag:
            assets = flash_attn_release_assets(tag)
            latest["flash-attn_assets_count"] = len(assets)
            latest["flash-attn_assets_sample"] = assets[:10]
            if torch_info.version and torch_info.cuda and torch_info.cxx11_abi is not None:
                torch_mm = ".".join(torch_info.version.split("+", 1)[0].split(".")[:2])
                cuda_tag_guess = "cu12" if torch_info.cuda.startswith("12") else ("cu" + torch_info.cuda.replace(".", ""))
                needle = FlashAttnWheelNeedle(
                    flash_attn_version=tag.lstrip("v"),
                    cuda_tag=cuda_tag_guess,
                    torch_major_minor=torch_mm,
                    cxx11abi="TRUE" if torch_info.cxx11_abi else "FALSE",
                    py_tag=py_tag,
                )
                expected = expected_flash_attn_wheel_name(needle)
                latest["flash-attn_expected_wheel"] = expected
                asset_set = set(assets)
                latest["flash-attn_expected_wheel_present"] = expected in asset_set
                # Also do a fuzzy match for the expected stack in case the filename differs.
                need = [f"torch{torch_mm}", needle.cuda_tag, needle.py_tag, f"cxx11abi{needle.cxx11abi}"]
                fuzzy = [a for a in assets if all(n in a for n in need)]
                latest["flash-attn_matching_wheels"] = fuzzy[:10]
    except Exception as exc:
        errors.append(f"flash-attn:{exc}")

    report["latest"] = latest
    if errors:
        report["notes"].append("Some online checks failed (network blocked or rate-limited).")
        report["notes"].extend(errors[:10])

    if torch_info.cuda and nvcc_ver and nvcc_ver != torch_info.cuda:
        report["notes"].append(
            f"nvcc CUDA {nvcc_ver} mismatches torch CUDA {torch_info.cuda}; building flash-attn from source will fail."
        )

    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(json.dumps(report, indent=2, sort_keys=True))
        print()
        print("Run with --json for machine-readable output.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
