#!/usr/bin/env python3
"""Qwen3-TTS local test hub CLI."""

from __future__ import annotations

import argparse
import inspect
import json
import math
import os
import shutil
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

DEFAULT_MODEL_CUSTOM = "Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice"
DEFAULT_MODEL_DESIGN = "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"
DEFAULT_MODEL_CLONE = "Qwen/Qwen3-TTS-12Hz-1.7B-Base"


def default_output(mode: str) -> Path:
    output_dir = Path(os.getenv("QWEN_TTS_OUTPUT_DIR", "outputs"))
    output_dir.mkdir(parents=True, exist_ok=True)
    ts = time.strftime("%Y%m%d-%H%M%S")
    return output_dir / f"{mode}-{ts}.wav"


def parse_dtype(dtype_name: str):
    import torch

    mapping = {
        "bf16": torch.bfloat16,
        "fp16": torch.float16,
        "fp32": torch.float32,
    }
    try:
        return mapping[dtype_name]
    except KeyError as exc:
        raise ValueError(f"Unsupported dtype: {dtype_name}") from exc


def resolve_model_path(model_ref: str) -> str:
    candidate = Path(model_ref).expanduser()
    if candidate.exists():
        return str(candidate.resolve())
    return model_ref


def pick_device(device_arg: str) -> str:
    import torch

    if device_arg != "auto":
        return device_arg
    return "cuda:0" if torch.cuda.is_available() else "cpu"


def lazy_import_tts():
    try:
        from qwen_tts import Qwen3TTSModel  # type: ignore[attr-defined]
    except Exception:
        # Backward compatibility for older package layouts.
        from qwen_tts.model import Qwen3TTSModel  # type: ignore[attr-defined]
        from qwen_tts.processor import Qwen3TTSProcessor  # type: ignore[attr-defined]
        return Qwen3TTSModel, Qwen3TTSProcessor

    Qwen3TTSProcessor = None
    try:
        from qwen_tts import Qwen3TTSProcessor as ImportedProcessor  # type: ignore[attr-defined]

        Qwen3TTSProcessor = ImportedProcessor
    except Exception:
        Qwen3TTSProcessor = None
    return Qwen3TTSModel, Qwen3TTSProcessor


def lazy_import_tts_config():
    try:
        from qwen_tts.core.models import Qwen3TTSConfig  # type: ignore[attr-defined]

        return Qwen3TTSConfig
    except Exception:
        try:
            # Backward compatibility for older package layouts.
            from qwen_tts.core.models.configuration_qwen3_tts import Qwen3TTSConfig  # type: ignore[attr-defined]

            return Qwen3TTSConfig
        except Exception:
            return None


def lazy_import_sf():
    import soundfile as sf

    return sf


@dataclass
class Pipeline:
    model: Any
    processor: Any | None
    device: str


def require_sox_binary() -> None:
    if shutil.which("sox") is not None:
        return
    raise RuntimeError(
        "Missing required system binary 'sox'. Install SoX first (outside this repo), then rerun. "
        "Ubuntu/Debian: sudo apt-get install -y sox; Arch: sudo pacman -S sox; "
        "macOS: brew install sox"
    )


def require_urandom_readable() -> None:
    # Some sandboxed environments expose /dev/urandom but deny reads. SoX may fail in that case.
    try:
        with open("/dev/urandom", "rb") as f:
            f.read(1)
        return
    except Exception:
        # If os.urandom works, it's still possible SoX will fail; keep the message focused.
        raise RuntimeError("Cannot read /dev/urandom in this environment; SoX/qwen-tts may not run here.")


def call_supported(fn: Any, *args: Any, **kwargs: Any):
    sig = inspect.signature(fn)
    accepts_var_kw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values())
    filtered: dict[str, Any] = {}
    for key, value in kwargs.items():
        if value is None:
            continue
        if accepts_var_kw or key in sig.parameters:
            filtered[key] = value
    return fn(*args, **filtered)


def first_audio(audio: Any):
    if isinstance(audio, (list, tuple)):
        if not audio:
            raise ValueError("Model returned empty audio list")
        return audio[0]
    return audio


def flash_attn_importable() -> bool:
    try:
        import flash_attn  # noqa: F401

        return True
    except Exception:
        return False


def set_config_dtype_recursive(config: Any, dtype: Any) -> None:
    try:
        setattr(config, "dtype", dtype)
    except Exception:
        pass

    sub_configs = getattr(config, "sub_configs", None)
    if not sub_configs:
        return
    if isinstance(sub_configs, dict):
        keys = sub_configs.keys()
    else:
        keys = sub_configs
    for key in keys:
        child = getattr(config, key, None)
        if child is not None:
            set_config_dtype_recursive(child, dtype)


def build_preconfigured_model_config(model_id: str, torch_dtype: Any, attn_impl: str):
    config_cls = lazy_import_tts_config()
    if config_cls is None:
        return None
    try:
        config = config_cls.from_pretrained(model_id)
    except Exception:
        return None
    set_config_dtype_recursive(config, torch_dtype)
    if attn_impl != "none":
        try:
            setattr(config, "_attn_implementation", attn_impl)
        except Exception:
            pass
    return config


def load_pipeline(model_ref: str, dtype_name: str, device_arg: str, attn_impl: str) -> Pipeline:
    import torch

    Qwen3TTSModel, Qwen3TTSProcessor = lazy_import_tts()
    model_id = resolve_model_path(model_ref)
    device = pick_device(device_arg)
    if attn_impl == "auto":
        attn_impl = "flash_attention_2" if flash_attn_importable() else "sdpa"
    torch_dtype = parse_dtype(dtype_name)
    kwargs_common: dict[str, Any] = {"device_map": device}
    if attn_impl != "none":
        kwargs_common["attn_implementation"] = attn_impl
    config = build_preconfigured_model_config(model_id, torch_dtype, attn_impl)
    if config is not None:
        kwargs_common["config"] = config

    # Different stacks disagree on whether the kwarg is `dtype` or `torch_dtype`.
    # Prefer `dtype` to avoid deprecation warnings, but fall back if unsupported.
    try:
        model = Qwen3TTSModel.from_pretrained(model_id, dtype=torch_dtype, **kwargs_common)
    except TypeError as exc:
        msg = str(exc)
        if "dtype" in msg and ("unexpected" in msg or "got an unexpected keyword" in msg):
            model = Qwen3TTSModel.from_pretrained(model_id, torch_dtype=torch_dtype, **kwargs_common)
        else:
            raise

    # Some stacks miss nested config dtype propagation; keep runtime config metadata consistent.
    inner_model = getattr(model, "model", model)
    cfg = getattr(inner_model, "config", None)
    if cfg is not None:
        set_config_dtype_recursive(cfg, torch_dtype)
    processor = Qwen3TTSProcessor.from_pretrained(model_id) if Qwen3TTSProcessor is not None else None
    return Pipeline(model=model, processor=processor, device=device)


def save_audio(audio: Any, sampling_rate: int, output_path: Path) -> None:
    sf = lazy_import_sf()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(output_path), audio, sampling_rate)


def print_metrics(start_time: float, audio: Any, sampling_rate: int, device: str) -> None:
    import torch

    elapsed = time.perf_counter() - start_time
    audio_seconds = float(len(audio)) / float(sampling_rate)
    rtf = elapsed / audio_seconds if audio_seconds > 0 else float("inf")
    print(f"inference_seconds={elapsed:.3f}")
    print(f"audio_seconds={audio_seconds:.3f}")
    print(f"realtime_factor={rtf:.3f}")
    if device.startswith("cuda") and torch.cuda.is_available():
        peak_gb = torch.cuda.max_memory_allocated() / (1024**3)
        print(f"cuda_peak_memory_gb={peak_gb:.2f}")


def mean(values: list[float]) -> float:
    return float(sum(values) / len(values)) if values else 0.0


def percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return float(ordered[0])
    k = (len(ordered) - 1) * (p / 100.0)
    f = int(math.floor(k))
    c = int(math.ceil(k))
    if f == c:
        return float(ordered[f])
    return float(ordered[f] + (ordered[c] - ordered[f]) * (k - f))


def run_custom(args: argparse.Namespace) -> int:
    import torch

    require_urandom_readable()
    pipeline = load_pipeline(args.model, args.dtype, args.device, args.attn_implementation)
    output = Path(args.output) if args.output else default_output("custom")
    if pipeline.device.startswith("cuda") and torch.cuda.is_available():
        torch.cuda.reset_peak_memory_stats()
        torch.cuda.synchronize()
    start_time = time.perf_counter()
    wavs, sr = call_supported(
        pipeline.model.generate_custom_voice,
        text=args.text,
        language=args.language,
        speaker=args.speaker,
        processor=pipeline.processor,
        instruct=args.instruct,
        max_new_tokens=args.max_new_tokens,
    )
    wav = first_audio(wavs)
    if pipeline.device.startswith("cuda") and torch.cuda.is_available():
        torch.cuda.synchronize()
    save_audio(wav, sr, output)
    print(f"output={output}")
    print_metrics(start_time, wav, sr, pipeline.device)
    return 0


def run_design(args: argparse.Namespace) -> int:
    import torch

    require_urandom_readable()
    pipeline = load_pipeline(args.model, args.dtype, args.device, args.attn_implementation)
    output = Path(args.output) if args.output else default_output("design")
    if pipeline.device.startswith("cuda") and torch.cuda.is_available():
        torch.cuda.reset_peak_memory_stats()
        torch.cuda.synchronize()
    start_time = time.perf_counter()
    wavs, sr = call_supported(
        pipeline.model.generate_voice_design,
        text=args.text,
        language=args.language,
        instruct=args.instruct,
        processor=pipeline.processor,
        max_new_tokens=args.max_new_tokens,
    )
    wav = first_audio(wavs)
    if pipeline.device.startswith("cuda") and torch.cuda.is_available():
        torch.cuda.synchronize()
    save_audio(wav, sr, output)
    print(f"output={output}")
    print_metrics(start_time, wav, sr, pipeline.device)
    return 0


def run_clone(args: argparse.Namespace) -> int:
    import torch

    require_urandom_readable()
    require_sox_binary()
    pipeline = load_pipeline(args.model, args.dtype, args.device, args.attn_implementation)
    output = Path(args.output) if args.output else default_output("clone")
    reference_path = str(Path(args.reference_audio).expanduser().resolve())
    if pipeline.device.startswith("cuda") and torch.cuda.is_available():
        torch.cuda.reset_peak_memory_stats()
        torch.cuda.synchronize()
    start_time = time.perf_counter()
    wavs, sr = call_supported(
        pipeline.model.generate_voice_clone,
        text=args.text,
        language=args.language,
        reference_audio_path=reference_path,
        reference_text=args.reference_text,
        ref_audio=reference_path,
        ref_text=args.reference_text,
        processor=pipeline.processor,
        max_new_tokens=args.max_new_tokens,
    )
    wav = first_audio(wavs)
    if pipeline.device.startswith("cuda") and torch.cuda.is_available():
        torch.cuda.synchronize()
    save_audio(wav, sr, output)
    print(f"output={output}")
    print_metrics(start_time, wav, sr, pipeline.device)
    return 0


def run_list_speakers(args: argparse.Namespace) -> int:
    pipeline = load_pipeline(args.model, args.dtype, args.device, args.attn_implementation)
    if pipeline.processor is not None and hasattr(pipeline.processor, "list_speakers"):
        speakers = pipeline.processor.list_speakers()
    elif hasattr(pipeline.model, "get_supported_speakers"):
        speakers = pipeline.model.get_supported_speakers()
    else:
        raise RuntimeError("Cannot list speakers with this qwen-tts version.")
    print(json.dumps(speakers, indent=2, ensure_ascii=True))
    return 0


def run_benchmark(args: argparse.Namespace) -> int:
    import torch

    pipeline = load_pipeline(args.model, args.dtype, args.device, args.attn_implementation)
    timings: list[float] = []
    audio_seconds: list[float] = []
    if pipeline.device.startswith("cuda") and torch.cuda.is_available():
        torch.cuda.reset_peak_memory_stats()
        torch.cuda.synchronize()

    for _ in range(args.warmup):
        call_supported(
            pipeline.model.generate_custom_voice,
            text=args.text,
            language=args.language,
            speaker=args.speaker,
            processor=pipeline.processor,
            instruct=args.instruct,
            max_new_tokens=args.max_new_tokens,
        )

    last_wav = None
    last_sr = None
    for i in range(args.runs):
        if pipeline.device.startswith("cuda") and torch.cuda.is_available():
            torch.cuda.synchronize()
        start_time = time.perf_counter()
        wavs, sr = call_supported(
            pipeline.model.generate_custom_voice,
            text=args.text,
            language=args.language,
            speaker=args.speaker,
            processor=pipeline.processor,
            instruct=args.instruct,
            max_new_tokens=args.max_new_tokens,
        )
        wav = first_audio(wavs)
        if pipeline.device.startswith("cuda") and torch.cuda.is_available():
            torch.cuda.synchronize()
        elapsed = time.perf_counter() - start_time
        timings.append(elapsed)
        audio_len = float(len(wav)) / float(sr)
        audio_seconds.append(audio_len)
        print(f"run={i + 1} inference_seconds={elapsed:.3f} audio_seconds={audio_len:.3f}")
        last_wav = wav
        last_sr = sr

    summary = {
        "runs": args.runs,
        "warmup": args.warmup,
        "avg_inference_seconds": mean(timings),
        "p50_inference_seconds": percentile(timings, 50),
        "p95_inference_seconds": percentile(timings, 95),
        "avg_audio_seconds": mean(audio_seconds),
        "avg_realtime_factor": mean(
            [infer / audio if audio > 0 else float("inf") for infer, audio in zip(timings, audio_seconds)]
        ),
        "device": pipeline.device,
    }
    if pipeline.device.startswith("cuda") and torch.cuda.is_available():
        summary["cuda_peak_memory_gb"] = float(torch.cuda.max_memory_allocated() / (1024**3))

    if args.summary_json:
        out_json = Path(args.summary_json)
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(summary, indent=2), encoding="utf-8")
        print(f"summary_json={out_json}")

    if args.save_last_audio and last_wav is not None and last_sr is not None:
        out_wav = Path(args.save_last_audio)
        save_audio(last_wav, last_sr, out_wav)
        print(f"benchmark_audio={out_wav}")

    print(json.dumps(summary, indent=2, ensure_ascii=True))
    return 0


def run_probe(_: argparse.Namespace) -> int:
    import importlib.metadata
    import platform

    print(f"python={platform.python_version()}")
    sox_path = shutil.which("sox")
    if sox_path:
        print(f"sox={sox_path}")
    else:
        print("sox=missing")
    try:
        require_urandom_readable()
        print("dev_urandom=readable")
    except Exception as exc:
        print(f"dev_urandom=unreadable error={exc}")

    try:
        import torch
    except Exception as exc:
        print(f"torch_import_error={exc}")
        torch = None

    if torch is not None:
        print(f"torch={torch.__version__}")
        print(f"cuda_available={torch.cuda.is_available()}")
        print(f"cuda_version={getattr(torch.version, 'cuda', None)}")
        if torch.cuda.is_available():
            idx = 0
            print(f"gpu_name={torch.cuda.get_device_name(idx)}")
            total = torch.cuda.get_device_properties(idx).total_memory / (1024**3)
            print(f"gpu_total_memory_gb={total:.2f}")

    for pkg in ("qwen-tts", "soundfile", "huggingface_hub"):
        try:
            version = importlib.metadata.version(pkg)
            print(f"{pkg}={version}")
        except importlib.metadata.PackageNotFoundError:
            print(f"{pkg}=not-installed")
    try:
        flash_version = importlib.metadata.version("flash-attn")
        print(f"flash-attn={flash_version}")
    except importlib.metadata.PackageNotFoundError:
        print("flash-attn=not-installed")
    try:
        import flash_attn  # noqa: F401

        print("flash-attn_importable=true")
    except Exception as exc:
        print(f"flash-attn_importable=false error={exc}")

    try:
        model_cls, processor_cls = lazy_import_tts()
        print(f"qwen_tts_model_class={model_cls.__name__}")
        print(f"qwen_tts_processor_class={'none' if processor_cls is None else processor_cls.__name__}")
    except Exception as exc:
        print(f"qwen_tts_api_error={exc}")
    return 0


def run_download(args: argparse.Namespace) -> int:
    from huggingface_hub import snapshot_download

    model_id = args.model
    target_dir = Path(args.local_dir) if args.local_dir else Path(os.getenv("QWEN_TTS_MODEL_DIR", "models")) / model_id.split("/")[-1]
    target_dir.parent.mkdir(parents=True, exist_ok=True)
    print(f"downloading_model={model_id}")
    print(f"local_dir={target_dir}")
    snapshot_download(
        repo_id=model_id,
        local_dir=str(target_dir),
        local_dir_use_symlinks=False,
        revision=args.revision,
        resume_download=True,
        allow_patterns=args.allow_pattern if args.allow_pattern else None,
    )
    print("download_complete=true")
    return 0


def add_shared_model_flags(parser: argparse.ArgumentParser, default_model: str) -> None:
    parser.add_argument("--model", default=default_model, help="HF repo id or local model directory")
    parser.add_argument("--dtype", default="bf16", choices=["bf16", "fp16", "fp32"])
    parser.add_argument("--device", default="auto", help="'auto', 'cpu', or 'cuda:0'")
    parser.add_argument(
        "--attn-implementation",
        default="auto",
        choices=["auto", "flash_attention_2", "sdpa", "eager", "none"],
    )
    parser.add_argument("--max-new-tokens", type=int, default=2048)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Qwen3-TTS testing hub")
    subparsers = parser.add_subparsers(dest="command", required=True)

    download = subparsers.add_parser("download", help="Download a model snapshot into local models directory")
    download.add_argument("--model", default=DEFAULT_MODEL_CUSTOM)
    download.add_argument("--local-dir", default=None, help="Output directory, default models/<model-name>")
    download.add_argument("--revision", default=None)
    download.add_argument(
        "--allow-pattern",
        action="append",
        default=[],
        help="Glob patterns to restrict files (repeatable)",
    )
    download.set_defaults(func=run_download)

    probe = subparsers.add_parser("probe", help="Print Python/Torch/GPU package state")
    probe.set_defaults(func=run_probe)

    speakers = subparsers.add_parser("list-speakers", help="List built-in speakers for custom voice model")
    add_shared_model_flags(speakers, DEFAULT_MODEL_CUSTOM)
    speakers.set_defaults(func=run_list_speakers)

    custom = subparsers.add_parser("custom", help="Generate with Qwen custom voice model")
    add_shared_model_flags(custom, DEFAULT_MODEL_CUSTOM)
    custom.add_argument("--text", required=True)
    custom.add_argument("--language", default="English")
    custom.add_argument("--speaker", default="serena")
    custom.add_argument("--instruct", default=None)
    custom.add_argument("--output", default=None)
    custom.set_defaults(func=run_custom)

    design = subparsers.add_parser("design", help="Generate with voice design model")
    add_shared_model_flags(design, DEFAULT_MODEL_DESIGN)
    design.add_argument("--text", required=True)
    design.add_argument("--language", default="English")
    design.add_argument("--instruct", required=True)
    design.add_argument("--output", default=None)
    design.set_defaults(func=run_design)

    clone = subparsers.add_parser("clone", help="Generate with voice clone model")
    add_shared_model_flags(clone, DEFAULT_MODEL_CLONE)
    clone.add_argument("--text", required=True)
    clone.add_argument("--language", default="English")
    clone.add_argument("--reference-audio", required=True, help="Path to reference wav/flac/mp3")
    clone.add_argument("--reference-text", default=None)
    clone.add_argument("--output", default=None)
    clone.set_defaults(func=run_clone)

    bench = subparsers.add_parser("benchmark", help="Benchmark repeated custom voice generation")
    add_shared_model_flags(bench, DEFAULT_MODEL_CUSTOM)
    bench.add_argument("--text", required=True)
    bench.add_argument("--language", default="English")
    bench.add_argument("--speaker", default="serena")
    bench.add_argument("--instruct", default=None)
    bench.add_argument("--runs", type=int, default=5)
    bench.add_argument("--warmup", type=int, default=1)
    bench.add_argument("--summary-json", default=None)
    bench.add_argument("--save-last-audio", default=None)
    bench.set_defaults(func=run_benchmark)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        return int(args.func(args))
    except KeyboardInterrupt:
        print("Interrupted", file=sys.stderr)
        return 130
    except Exception as exc:
        print(f"error={exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
