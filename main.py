from fastapi import FastAPI, UploadFile, File, HTTPException
import os

from fastapi.responses import HTMLResponse, JSONResponse

from ocr import extract_text, OCRException
from extractor import extract_document
from validator import validate
from database import save_to_db
from utils import save_json, save_upload_file, is_allowed_file

app = FastAPI()
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def home():
    # Serve the simple frontend UI
    try:
        with open("index.html", "r", encoding="utf-8") as f:
            return HTMLResponse(f.read())
    except FileNotFoundError:
        return HTMLResponse(
            "<h3>index.html not found</h3><p>Place index.html in the project root.</p>",
            status_code=404,
        )


@app.get("/api/health")
def api_health():
    return {"message": "Automated Document Processing API"}

@app.post("/process/")
async def process_document(file: UploadFile = File(...)):
    if not file or not file.filename:
        raise HTTPException(status_code=400, detail="No file provided")

    if not is_allowed_file(file.filename):
        raise HTTPException(
            status_code=400,
            detail="Unsupported file type. Please upload a .jpg, .jpeg, or .png image.",
        )

    try:
        file_path = await save_upload_file(file)

        # OCR
        text = extract_text(file_path)

        # Extract (includes confidence + basic semantic validation)
        extraction = extract_document(text)
        data = extraction.get("data") or {}
        confidence = extraction.get("confidence") or {}

        # Validate (project-level rules)
        errors = validate(data)
        # Merge extraction errors + validator errors
        merged_errors = []
        merged_errors.extend(extraction.get("errors") or [])
        merged_errors.extend(errors or [])
        merged_errors = list(dict.fromkeys(merged_errors))

        success = len(merged_errors) == 0

        # Save JSON
        json_path = save_json(
            {
                "success": success,
                "data": data,
                "errors": merged_errors,
                "confidence": confidence,
            },
            os.path.basename(file_path),
        )

        # Save to MongoDB
        doc_id = save_to_db(
            {
                **data,
                "errors": merged_errors,
                "confidence": confidence,
                "file": os.path.basename(file_path),
            }
        )

        return {
            "success": success,
            "data": data,
            "errors": merged_errors,
            "confidence": confidence,
            "document_id": doc_id,
            "json_file": json_path,
        }
    except OCRException as e:
        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "error": "OCR failed",
                "detail": str(e),
            },
        )
    except HTTPException:
        raise
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "error": "Internal server error",
                "detail": str(e),
            },
        )