from pathlib import Path


PROJECT_ROOT = Path(__file__).parent.parent.parent.resolve()
OUTPUTS_DIR = PROJECT_ROOT / "outputs"
TEMP_UPLOADS_DIR = OUTPUTS_DIR / "tmp_uploads"


def get_output_files() -> list[dict]:
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

    files = []
    for f in OUTPUTS_DIR.rglob("*"):
        if f.is_file() and f.name != ".gitkeep":
            stat = f.stat()
            rel_path = f.relative_to(OUTPUTS_DIR)
            files.append(
                {
                    "name": str(rel_path),
                    "path": str(f),
                    "size_bytes": stat.st_size,
                    "modified_epoch": stat.st_mtime,
                    "url": f"/api/outputs/{rel_path}",
                }
            )

    files.sort(key=lambda x: x["modified_epoch"], reverse=True)
    return files


def ensure_temp_dir():
    TEMP_UPLOADS_DIR.mkdir(parents=True, exist_ok=True)


def save_temp_file(filename: str, content: bytes) -> Path:
    ensure_temp_dir()
    safe_name = Path(filename).name
    if not safe_name or safe_name in (".", ".."):
        safe_name = "upload"
    temp_path = TEMP_UPLOADS_DIR / safe_name
    temp_path.write_bytes(content)
    return temp_path


def delete_temp_file(path: Path) -> None:
    if path.exists() and path.is_file():
        try:
            path.unlink()
        except Exception:
            pass


def get_allowed_extensions() -> set:
    return {"wav", "mp3", "flac", "m4a", "ogg"}


def is_allowed_audio_file(filename: str) -> bool:
    ext = filename.lower().split(".")[-1] if "." in filename else ""
    return ext in get_allowed_extensions()
