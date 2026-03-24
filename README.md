# 📄 Automated Document Processing (OCR + FastAPI)

This project lets you upload an invoice/receipt image, run OCR (Tesseract), extract key fields, validate them, and save the result as JSON.

## ✅ What it supports (current)

- Upload **images only**: `.jpg`, `.jpeg`, `.png`
- OCR using **Tesseract** (must be installed on your machine)
- Extract fields:
  - Name
  - Date
  - Amount
  - Invoice ID
- Save results to JSON under `backend/storage/outputs/`
- Optional MongoDB save (if configured)

## 🧰 Tech Stack

- Backend: FastAPI + Uvicorn
- OCR: Tesseract + pytesseract
- Image handling: Pillow
- Frontend: plain HTML/CSS/JS (served by the backend)
- Database (optional): MongoDB (PyMongo)

## 📁 Folder Structure

```
automated-document-processing/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py          # FastAPI app (routes)
│   │   ├── ocr.py           # OCR logic
│   │   ├── extractor.py     # Extraction + confidence scoring
│   │   ├── validator.py     # Validation rules
│   │   ├── database.py      # MongoDB integration (optional)
│   │   └── utils.py         # File save helpers
│   └── storage/
│       ├── uploads/         # Saved uploaded images
│       └── outputs/         # Saved JSON outputs
├── frontend/
│   └── index.html           # UI (served at http://127.0.0.1:8000/)
├── requirements.txt
├── .env.example
└── README.md
```

## 🚀 Run From Start to Finish (Beginner Steps)

### 1) Install Python packages

Create and activate a virtual environment (recommended):

Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```powershell
pip install -r requirements.txt
```

### 2) Install Tesseract OCR

1. Download & install (Windows):
   https://github.com/UB-Mannheim/tesseract/wiki
2. Verify it works:

```powershell
tesseract --version
```

If `tesseract` is not recognized, you can still run the project by setting `TESSERACT_CMD` in your `.env` (next step).

### 3) Create your `.env`

Copy `.env.example` to `.env` and edit it:

```env
# MongoDB (optional)
MONGO_URI=
DB_NAME=document_db

# Storage paths (relative to ./backend)
UPLOAD_DIR=storage/uploads
OUTPUT_DIR=storage/outputs

# Tesseract (Windows example)
TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe
```

Notes:

- If you don’t want MongoDB, you can leave `MONGO_URI` empty. The API will still work; DB save will fail silently and return `"local-id"`.
- Do not commit `.env` to GitHub.

### 4) Start the backend server

Run the API (from the repo root):

```powershell
cd backend
python -m uvicorn app.main:app --reload
```

Open the UI:

```
http://127.0.0.1:8000/
```

Open Swagger API docs:

```
http://127.0.0.1:8000/docs
```

### 5) Upload an image and see the output

1. Use the UI at `/` to upload an invoice image.
2. The backend saves:
   - uploaded image: `backend/storage/uploads/`
   - JSON output: `backend/storage/outputs/`

## 🔌 API Endpoints

- `GET /` → Frontend UI
- `GET /api/health` → Health check JSON
- `POST /process/` → Upload image and extract fields

## 📦 Example API Response

```json
{
  "success": true,
  "data": {
    "name": "John Doe",
    "date": "2024-03-01",
    "amount": "1200.00",
    "invoice_id": "INV123"
  },
  "errors": [],
  "confidence": {
    "name": 80,
    "date": 75,
    "amount": 90,
    "invoice_id": 70
  },
  "document_id": "local-id",
  "json_file": "backend/storage/outputs/sample.json"
}
```

## ⚠️ Troubleshooting

- If OCR fails, confirm Tesseract is installed and `TESSERACT_CMD` points to `tesseract.exe`.
- Extraction accuracy depends heavily on image quality and OCR output.

## 👨‍💻 Author

Nirmal sai kumar T
