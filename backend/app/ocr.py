from pathlib import Path
import os
import pytesseract
from PIL import Image
from dotenv import load_dotenv

_DEFAULT_TESSERACT_WINDOWS = r"C:\Program Files\Tesseract-OCR\tesseract.exe"


def _configure_tesseract() -> None:
    # Load .env if present (important when running locally)
    load_dotenv()

    tesseract_cmd = os.getenv("TESSERACT_CMD")
    if tesseract_cmd:
        pytesseract.pytesseract.tesseract_cmd = tesseract_cmd
        return

    if os.path.exists(_DEFAULT_TESSERACT_WINDOWS):
        pytesseract.pytesseract.tesseract_cmd = _DEFAULT_TESSERACT_WINDOWS


class OCRException(Exception):
    pass


def extract_text(file_path: str) -> str:
    """
    Extract text from image file using Tesseract OCR
    """

    try:
        image = Image.open(file_path).convert("RGB")
    except Exception as e:
        raise OCRException(f"Failed to open image: {e}")

    try:
        _configure_tesseract()
        text = pytesseract.image_to_string(image)
    except Exception as e:
        raise OCRException(
            f"OCR failed: {e}. If you're on Windows, ensure Tesseract is installed and either on PATH or set TESSERACT_CMD in .env."
        )

    return text.strip()
