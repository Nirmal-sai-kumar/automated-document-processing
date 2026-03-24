import json
import os
from datetime import datetime
from pathlib import Path


ALLOWED_EXTENSIONS = [".jpg", ".jpeg", ".png"]


def is_allowed_file(filename):
    ext = Path(filename).suffix.lower()
    return ext in ALLOWED_EXTENSIONS


def safe_filename(name):
    name = os.path.basename(name).replace(" ", "_")
    return name if name else "upload"


async def save_upload_file(upload):
    os.makedirs("uploads", exist_ok=True)

    filename = safe_filename(upload.filename)
    file_path = f"uploads/{datetime.now().strftime('%Y%m%d_%H%M%S')}_{filename}"

    with open(file_path, "wb") as f:
        content = await upload.read()
        f.write(content)

    return file_path


def save_json(data, filename):
    os.makedirs("outputs", exist_ok=True)

    name = filename.split(".")[0]
    path = f"outputs/{name}.json"

    with open(path, "w") as f:
        json.dump(data, f, indent=4)

    return path