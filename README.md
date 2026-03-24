# 📄 Automated Document Processing Pipeline

A full-stack project that extracts, validates, and stores structured data from documents (images/PDFs) using OCR and FastAPI.

---

## 🚀 Features

* 📤 Upload documents (PDF, JPG, PNG, etc.)
* 🔍 Extract text using **Tesseract OCR**
* 🧠 Automatically extract key fields:

  * Name
  * Date
  * Amount
  * Invoice ID
* ✅ Validate extracted data
* 💾 Save results as JSON
* 🗄️ Optional MongoDB storage
* 🌐 Simple frontend UI for interaction

---

## 🏗️ Tech Stack

| Layer     | Technology            |
| --------- | --------------------- |
| Backend   | FastAPI               |
| OCR       | Tesseract             |
| Image/PDF | PIL + PyMuPDF         |
| Database  | MongoDB (optional)    |
| Frontend  | HTML, CSS, JavaScript |

---

## 📁 Project Structure

```
automated_document_processing/
│
├── main.py              # FastAPI app
├── ocr.py               # OCR logic
├── extractor.py         # Field extraction
├── validator.py         # Validation logic
├── database.py          # MongoDB integration
├── utils.py             # Helper functions
│
├── index.html           # Frontend UI
│
├── uploads/             # Uploaded files
├── outputs/             # JSON outputs
│
├── .env                 # Environment variables
└── README.md
```

---

## ⚙️ Setup Instructions

### 1️⃣ Install Dependencies

```bash
pip install fastapi uvicorn pytesseract pillow pymupdf python-multipart pymongo
```

---

### 2️⃣ Install Tesseract OCR

Download & install:

👉 https://github.com/UB-Mannheim/tesseract/wiki

After install, verify:

```bash
tesseract --version
```

---

### 3️⃣ Configure `.env`

```env
MONGO_URI=
DB_NAME=document_db
COLLECTION_NAME=documents

UPLOAD_DIR=uploads
OUTPUT_DIR=outputs

TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe
```

---

### 4️⃣ Run Backend

```bash
uvicorn main:app --reload
```

👉 Open API docs:

```
http://127.0.0.1:8000/docs
```

---

### 5️⃣ Run Frontend

#### Option 1 (Recommended)

Use VS Code Live Server

```
Right-click index.html → Open with Live Server
```

#### Option 2

Open manually:

```
file:///.../index.html
```

---

## 📤 How It Works

1. Upload a document
2. OCR extracts raw text
3. Regex extracts fields
4. Validation checks correctness
5. JSON is generated
6. Data optionally stored in MongoDB

---

## 📊 Example Output

```json
{
  "success": true,
  "data": {
    "name": "John Doe",
    "date": "2024-03-01",
    "amount": "$1200",
    "invoice_id": "INV123"
  },
  "errors": [],
  "document_id": "local-id",
  "json_file": "outputs/file.json"
}
```

---

## ⚠️ Known Issues

* OCR accuracy depends on image quality
* Dates may need normalization
* Invoice extraction can vary by format

---

## 🔥 Future Improvements

* Drag & Drop upload UI
* File preview before upload
* Better NLP-based extraction
* Authentication system
* Deployment (Render / Vercel / Docker)

---

## 👨‍💻 Author

**Akhil P**

---

## ⭐ If you like this project

Give it a ⭐ on GitHub!
