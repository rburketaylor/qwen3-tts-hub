import shutil
import re
import json
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, UploadFile, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from .runner import run_cli, CliResult
from .schemas import (
    HealthResponse,
    ProbeResponse,
    SpeakersRequest,
    SpeakersResponse,
    DownloadRequest,
    DownloadResponse,
    GenerateCustomRequest,
    GenerateDesignRequest,
    GenerateCloneRequest,
    BenchmarkRequest,
    GenerateResponse,
    BenchmarkResponse,
    OutputsResponse,
    OutputFile,
)
from . import files


PROJECT_ROOT = Path(__file__).parent.parent.parent.resolve()
VENV_PYTHON = PROJECT_ROOT / ".venv" / "bin" / "python"


def check_health() -> HealthResponse:
    venv_present = VENV_PYTHON.exists()
    sox_present = shutil.which("sox") is not None

    return HealthResponse(
        ok=True,
        project_root=str(PROJECT_ROOT),
        venv_present=venv_present,
        sox_present=sox_present,
    )


def parse_probe_output(stdout: str) -> dict[str, str]:
    parsed = {}
    for line in stdout.strip().split("\n"):
        if "=" in line:
            key, value = line.split("=", 1)
            parsed[key.strip()] = value.strip()
    return parsed


def parse_metrics(stdout: str) -> tuple[Optional[str], dict[str, float]]:
    output_path = None
    metrics = {}

    for line in stdout.strip().split("\n"):
        if line.startswith("output="):
            output_path = line.split("=", 1)[1].strip()
        elif "=" in line:
            key, value = line.split("=", 1)
            try:
                metrics[key.strip()] = float(value.strip())
            except ValueError:
                pass

    return output_path, metrics


def parse_benchmark_summary(stdout: str) -> dict[str, float]:
    try:
        start = stdout.rfind("{")
        end = stdout.rfind("}") + 1
        if start >= 0 and end > start:
            return json.loads(stdout[start:end])
    except json.JSONDecodeError:
        pass
    return {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    files.ensure_temp_dir()
    yield


app = FastAPI(title="Qwen3-TTS Web API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health", response_model=HealthResponse)
def health():
    return check_health()


@app.post("/api/probe", response_model=ProbeResponse)
def probe():
    result = run_cli(["probe"], timeout=60)
    return ProbeResponse(
        ok=result.exit_code == 0,
        stdout=result.stdout,
        parsed=parse_probe_output(result.stdout),
    )


@app.post("/api/speakers", response_model=SpeakersResponse)
def speakers(req: SpeakersRequest):
    args = ["list-speakers"]
    if req.model:
        args.extend(["--model", req.model])

    result = run_cli(args, timeout=300)

    speakers_list = []
    if result.exit_code == 0:
        try:
            speakers_list = json.loads(result.stdout.strip())
        except json.JSONDecodeError:
            pass

    return SpeakersResponse(
        ok=result.exit_code == 0,
        speakers=speakers_list,
        stdout=result.stdout,
    )


@app.post("/api/download", response_model=DownloadResponse)
def download(req: DownloadRequest):
    args = ["download", "--model", req.model]
    if req.local_dir:
        args.extend(["--local-dir", req.local_dir])
    if req.revision:
        args.extend(["--revision", req.revision])
    if req.allow_pattern:
        for pattern in req.allow_pattern:
            args.extend(["--allow-pattern", pattern])

    result = run_cli(args, timeout=3600)

    return DownloadResponse(
        ok=result.exit_code == 0,
        stdout=result.stdout,
    )


@app.post("/api/generate/custom", response_model=GenerateResponse)
def generate_custom(req: GenerateCustomRequest):
    args = ["custom", "--text", req.text]
    if req.model:
        args.extend(["--model", req.model])
    if req.language:
        args.extend(["--language", req.language])
    if req.speaker:
        args.extend(["--speaker", req.speaker])
    if req.instruct:
        args.extend(["--instruct", req.instruct])
    if req.dtype:
        args.extend(["--dtype", req.dtype])
    if req.device:
        args.extend(["--device", req.device])
    if req.attn_implementation:
        args.extend(["--attn-implementation", req.attn_implementation])
    if req.max_new_tokens:
        args.extend(["--max-new-tokens", str(req.max_new_tokens)])
    if req.output:
        args.extend(["--output", req.output])

    result = run_cli(args, timeout=1200)

    output_path, metrics = parse_metrics(result.stdout)

    return GenerateResponse(
        ok=result.exit_code == 0,
        output_path=output_path,
        metrics=metrics,
        stdout=result.stdout,
    )


@app.post("/api/generate/design", response_model=GenerateResponse)
def generate_design(req: GenerateDesignRequest):
    args = ["design", "--text", req.text, "--instruct", req.instruct]
    if req.model:
        args.extend(["--model", req.model])
    if req.language:
        args.extend(["--language", req.language])
    if req.dtype:
        args.extend(["--dtype", req.dtype])
    if req.device:
        args.extend(["--device", req.device])
    if req.attn_implementation:
        args.extend(["--attn-implementation", req.attn_implementation])
    if req.max_new_tokens:
        args.extend(["--max-new-tokens", str(req.max_new_tokens)])
    if req.output:
        args.extend(["--output", req.output])

    result = run_cli(args, timeout=1200)

    output_path, metrics = parse_metrics(result.stdout)

    return GenerateResponse(
        ok=result.exit_code == 0,
        output_path=output_path,
        metrics=metrics,
        stdout=result.stdout,
    )


@app.post("/api/generate/clone", response_model=GenerateResponse)
async def generate_clone(
    text: str = File(...),
    reference_audio_file: UploadFile = File(...),
    reference_text: Optional[str] = File(None),
    language: str = File("English"),
    dtype: str = File("bf16"),
    device: str = File("auto"),
    attn_implementation: str = File("auto"),
    max_new_tokens: int = File(2048),
    output: Optional[str] = File(None),
):
    if not files.is_allowed_audio_file(reference_audio_file.filename or ""):
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type. Allowed: {', '.join(files.get_allowed_extensions())}",
        )

    if reference_audio_file.size and reference_audio_file.size > 25 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File too large. Max 25 MB.")

    content = await reference_audio_file.read()

    import uuid

    safe_filename = f"{uuid.uuid4()}_{reference_audio_file.filename}"
    temp_path = files.save_temp_file(safe_filename, content)

    try:
        args = [
            "clone",
            "--text",
            text,
            "--reference-audio",
            str(temp_path),
            "--language",
            language,
            "--dtype",
            dtype,
            "--device",
            device,
            "--attn-implementation",
            attn_implementation,
            "--max-new-tokens",
            str(max_new_tokens),
        ]
        if reference_text:
            args.extend(["--reference-text", reference_text])
        if output:
            args.extend(["--output", output])

        result = run_cli(args, timeout=1200)

        output_path, metrics = parse_metrics(result.stdout)

        return GenerateResponse(
            ok=result.exit_code == 0,
            output_path=output_path,
            metrics=metrics,
            stdout=result.stdout,
        )
    finally:
        files.delete_temp_file(temp_path)


@app.post("/api/benchmark", response_model=BenchmarkResponse)
def benchmark(req: BenchmarkRequest):
    args = [
        "benchmark",
        "--text",
        req.text,
        "--runs",
        str(req.runs),
        "--warmup",
        str(req.warmup),
    ]
    if req.model:
        args.extend(["--model", req.model])
    if req.speaker:
        args.extend(["--speaker", req.speaker])
    if req.language:
        args.extend(["--language", req.language])
    if req.instruct:
        args.extend(["--instruct", req.instruct])
    if req.dtype:
        args.extend(["--dtype", req.dtype])
    if req.device:
        args.extend(["--device", req.device])
    if req.attn_implementation:
        args.extend(["--attn-implementation", req.attn_implementation])
    if req.max_new_tokens:
        args.extend(["--max-new-tokens", str(req.max_new_tokens)])

    summary_path = files.OUTPUTS_DIR / "benchmark-summary.json"
    args.extend(["--summary-json", str(summary_path)])

    result = run_cli(args, timeout=1800)

    summary = {}
    if summary_path.exists():
        try:
            summary = json.loads(summary_path.read_text())
        except json.JSONDecodeError:
            summary = parse_benchmark_summary(result.stdout)
    else:
        summary = parse_benchmark_summary(result.stdout)

    return BenchmarkResponse(
        ok=result.exit_code == 0,
        summary=summary,
        stdout=result.stdout,
    )


@app.get("/api/outputs", response_model=OutputsResponse)
def list_outputs():
    raw_files = files.get_output_files()

    output_files = []
    for f in raw_files:
        output_files.append(OutputFile(**f))

    return OutputsResponse(
        ok=True,
        files=output_files,
    )


@app.get("/api/outputs/{path:path}")
def get_output(path: str):
    safe_path = files.OUTPUTS_DIR / path

    if not safe_path.exists():
        raise HTTPException(status_code=404, detail="File not found")

    if not safe_path.is_file():
        raise HTTPException(status_code=400, detail="Not a file")

    try:
        safe_path.relative_to(files.OUTPUTS_DIR)
    except ValueError:
        raise HTTPException(status_code=403, detail="Path traversal denied")

    def iterfile():
        with open(safe_path, "rb") as f:
            yield from f

    import mimetypes

    content_type, _ = mimetypes.guess_type(str(safe_path))
    if content_type is None:
        content_type = "application/octet-stream"

    return Response(
        content=iterfile(),
        media_type=content_type,
        headers={
            "Accept-Ranges": "bytes",
            "Content-Disposition": f'inline; filename="{safe_path.name}"',
        },
    )
