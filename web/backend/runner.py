import subprocess
import os
from pathlib import Path
from dataclasses import dataclass
from typing import Any


PROJECT_ROOT = Path(__file__).parent.parent.parent.resolve()
RUN_SCRIPT = PROJECT_ROOT / "scripts" / "run_in_env.sh"
SCRIPT_CLI = PROJECT_ROOT / "scripts" / "qwen_tts_hub.py"


@dataclass
class CliResult:
    exit_code: int
    stdout: str
    duration_sec: float


def run_cli(
    args: list[str],
    timeout: int = 1200,
    cwd: Path | None = None,
) -> CliResult:
    cmd = [str(RUN_SCRIPT), "python", str(SCRIPT_CLI)] + args

    if cwd is None:
        cwd = PROJECT_ROOT

    import time

    start = time.perf_counter()

    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        cwd=str(cwd),
        timeout=timeout,
    )

    duration = time.perf_counter() - start

    return CliResult(
        exit_code=result.returncode,
        stdout=result.stdout + result.stderr,
        duration_sec=duration,
    )


def run_cli_with_input(
    args: list[str],
    timeout: int = 1200,
    input_text: str | None = None,
    cwd: Path | None = None,
) -> CliResult:
    cmd = [str(RUN_SCRIPT), "python", str(SCRIPT_CLI)] + args

    if cwd is None:
        cwd = PROJECT_ROOT

    import time

    start = time.perf_counter()

    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        cwd=str(cwd),
        timeout=timeout,
        input=input_text,
    )

    duration = time.perf_counter() - start

    return CliResult(
        exit_code=result.returncode,
        stdout=result.stdout + result.stderr,
        duration_sec=duration,
    )
