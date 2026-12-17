from pydantic import BaseModel, Field
from typing import Optional


class HealthResponse(BaseModel):
    ok: bool
    project_root: str
    venv_present: bool
    sox_present: bool


class ProbeResponse(BaseModel):
    ok: bool
    stdout: str
    parsed: dict[str, str] = {}


class SpeakersRequest(BaseModel):
    model: Optional[str] = "Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice"


class SpeakersResponse(BaseModel):
    ok: bool
    speakers: list[str] = []
    stdout: str


class DownloadRequest(BaseModel):
    model: str
    local_dir: Optional[str] = None
    revision: Optional[str] = None
    allow_pattern: Optional[list[str]] = None


class DownloadResponse(BaseModel):
    ok: bool
    stdout: str


class GenerateCustomRequest(BaseModel):
    model: Optional[str] = None
    text: str
    language: Optional[str] = "English"
    speaker: Optional[str] = "serena"
    instruct: Optional[str] = None
    dtype: Optional[str] = "bf16"
    device: Optional[str] = "auto"
    attn_implementation: Optional[str] = "auto"
    max_new_tokens: Optional[int] = 2048
    output: Optional[str] = None


class GenerateDesignRequest(BaseModel):
    model: Optional[str] = None
    text: str
    language: Optional[str] = "English"
    instruct: str
    dtype: Optional[str] = "bf16"
    device: Optional[str] = "auto"
    attn_implementation: Optional[str] = "auto"
    max_new_tokens: Optional[int] = 2048
    output: Optional[str] = None


class GenerateCloneRequest(BaseModel):
    text: str
    reference_text: Optional[str] = None
    language: Optional[str] = "English"
    dtype: Optional[str] = "bf16"
    device: Optional[str] = "auto"
    attn_implementation: Optional[str] = "auto"
    max_new_tokens: Optional[int] = 2048
    output: Optional[str] = None


class BenchmarkRequest(BaseModel):
    text: str
    model: Optional[str] = None
    speaker: Optional[str] = "serena"
    language: Optional[str] = "English"
    instruct: Optional[str] = None
    runs: Optional[int] = 5
    warmup: Optional[int] = 1
    dtype: Optional[str] = "bf16"
    device: Optional[str] = "auto"
    attn_implementation: Optional[str] = "auto"
    max_new_tokens: Optional[int] = 2048


class GenerateResponse(BaseModel):
    ok: bool
    output_path: Optional[str] = None
    metrics: dict[str, float] = {}
    stdout: str


class BenchmarkResponse(BaseModel):
    ok: bool
    summary: dict[str, float | int | str] = {}
    stdout: str


class OutputFile(BaseModel):
    name: str
    path: str
    size_bytes: int
    modified_epoch: float
    url: str


class OutputsResponse(BaseModel):
    ok: bool
    files: list[OutputFile] = []
