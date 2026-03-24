import json
import os
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv


load_dotenv()

ALLOWED_EXTENSIONS = [".jpg", ".jpeg", ".png"]

_BACKEND_DIR = Path(__file__).resolve().parents[1]
_REPO_ROOT_DIR = Path(__file__).resolve().parents[2]


def _resolve_dir(env_name: str, default_rel: str) -> Path:
    raw = os.getenv(env_name) or default_rel
    p = Path(raw)
    if not p.is_absolute():
        p = _BACKEND_DIR / p
    return p


_UPLOADS_DIR = _resolve_dir("UPLOAD_DIR", "storage/uploads")
_OUTPUTS_DIR = _resolve_dir("OUTPUT_DIR", "storage/outputs")


def is_allowed_file(filename: str) -> bool:
    ext = Path(filename).suffix.lower()
    return ext in ALLOWED_EXTENSIONS


def safe_filename(name: str) -> str:
    name = os.path.basename(name).replace(" ", "_")
    return name if name else "upload"


async def save_upload_file(upload) -> str:
    _UPLOADS_DIR.mkdir(parents=True, exist_ok=True)

    filename = safe_filename(upload.filename)
    file_path = _UPLOADS_DIR / f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{filename}"

    with open(file_path, "wb") as f:
        content = await upload.read()
        f.write(content)

    return str(file_path)


def save_json(data: dict, filename: str) -> str:
    _OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

    name = Path(filename).stem
    path = _OUTPUTS_DIR / f"{name}.json"

    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)

    # Prefer returning a stable repo-relative path (easier to read + consistent across machines)
    try:
        return path.relative_to(_REPO_ROOT_DIR).as_posix()
    except Exception:
        return str(path)
