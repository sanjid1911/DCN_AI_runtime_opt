# ACORD Data Extractor API

A professional, scalable API for extracting structured data from PDF documents using AI-powered organization. Supports both ACORD insurance forms and universal document types.

---

## ✨ Features

| Feature | Description |
|---------|-------------|
| 📄 **Smart Document Detection** | Automatically detects ACORD forms vs general documents |
| 🔄 **Dual Extraction Pipelines** | ACORD-optimized + Universal (any PDF) pipelines |
| ⚡ **Parallel Processing** | PyPDF + OCR run simultaneously for maximum speed |
| 🧠 **AI-Powered Organization** | GPT-4-turbo for intelligent data structuring |
| 📊 **Structured JSON Output** | Clean, organized, ready-to-use output format |

---

## 🏗️ Architecture

```
PDF Upload
    ↓
┌─── Smart Detection ────────────────────────────────┐
│  Is this a fillable ACORD form?                    │
└────────────────────────────────────────────────────┘
    ↓                           ↓
  YES (ACORD)                NO (Universal)
    ↓                           ↓
┌─────────────────┐     ┌─────────────────────────────┐
│ ACORD Pipeline  │     │ Universal Pipeline          │
│ • PyPDF forms   │     │ • PyPDF + OCR (parallel)    │
│ • Field mapping │     │ • Smart text selection      │
│ • AI organize   │     │ • AI organize               │
└─────────────────┘     └─────────────────────────────┘
    ↓                           ↓
       └──────── JSON Response ────────┘
```

---

## 📁 Project Structure

```
├── app/
│   ├── app.py                    # FastAPI application entry point
│   ├── config/                   # Configuration management
│   ├── constants/                # Static data & ACORD field mappings
│   ├── modules/
│   │   ├── extraction/           # ACORD extraction (controller + service)
│   │   └── universal/            # Universal PDF extractor
│   ├── routes/                   # API route definitions
│   │   ├── index.py              # Route aggregation
│   │   └── extraction.py         # Extraction endpoints
│   ├── services/
│   │   ├── acord/                # ACORD-specific processing pipeline
│   │   └── ai/                   # OpenAI GPT-4 service
│   └── utils/                    # Utility functions
├── output/                       # Extracted JSON outputs
├── uploads/                      # Temporary file uploads
├── .env.example                  # Environment variable template
├── Pipfile                       # Pipenv dependencies
└── requirements.txt              # Pip requirements
```

---

## 🚀 Installation

### Prerequisites

- **Python 3.10+**
- **Pipenv** (recommended) or pip
- **OpenAI API Key**

#### For Universal Extraction (OCR Support):
- [Tesseract OCR](https://github.com/UB-Mannheim/tesseract/wiki)
- [Poppler](https://github.com/oschwartz10612/poppler-windows/releases) (Windows only)

### Setup Steps

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd Acord_Data_Extractor
   ```

2. **Create environment file**
   ```bash
   cp .env.example .env
   ```
   
   Edit `.env` and configure your settings (see [Configuration](#configuration))

3. **Install dependencies**
   ```bash
   # Using Pipenv (recommended)
   pipenv install
   
   # Or using pip
   pip install -r requirements.txt
   ```

---

## ▶️ Running the Application

```bash
# Using Pipenv
pipenv run uvicorn app.app:app --reload --port 8001

# Or direct Python
python -m uvicorn app.app:app --reload --port 8001
```

The API will be available at: `http://localhost:8001`

### Interactive Documentation

| Interface | URL |
|-----------|-----|
| **Swagger UI** | http://localhost:8001/docs |
| **ReDoc** | http://localhost:8001/redoc |

---

## 📡 API Reference

### Base Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/` | API information and status |
| `GET` | `/health` | Health check endpoint |

### Extraction Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/extract` | **Smart extraction** - auto-detects document type |
| `POST` | `/api/extract-acord` | Force ACORD pipeline extraction |
| `POST` | `/api/detect-acord` | Detect if PDF is an ACORD form |

---

### `POST /api/extract`

Smart extraction endpoint that automatically detects the document type and uses the optimal extraction pipeline.

**Request:**
```bash
curl -X POST "http://localhost:8001/api/extract" \
  -F "File=@your-document.pdf"
```

**Request Configuration:**

| Component | Setting | Description |
|-----------|---------|-------------|
| **Method** | `POST` | |
| **Body Type** | `form-data` | Select `form-data` in Postman/clients |
| **Key** | `File` | **Case-insensitive** (accepts `File` or `file`). Set type to **File** (not Text). |
| **Value** | `[Binary PDF]` | Upload your actual `.pdf` document here. |

> 💡 **Note for Postman Users:**
> 1. Go to **Body** tab
> 2. Select **form-data**
> 3. In the **Key** column, type `File` (or `file`)
> 4. Hover over the Key field, click the dropdown, and change Text -> **File**
> 5. largely Upload your PDF in the **Value** column
```json
{
  "success": true,
  "formatted_data": {
    "information": { ... },
    "general_liability": { ... },
    "automobile_liability": { ... },
    "umbrella_liability": { ... },
    "workers_comp": { ... },
    "other_data": { ... }
  },
  "document_type": "ACORD Form",
  "extraction_method": "acord_pipeline",
  "file_info": {
    "filename": "certificate.pdf",
    "size_bytes": 125432
  }
}
```

**Error Response:**
```json
{
  "success": false,
  "error": "Error description"
}
```

---

### `POST /api/extract-acord`

Forces the ACORD extraction pipeline regardless of auto-detection.

**Request:**
```bash
curl -X POST "http://localhost:8001/api/extract-acord" \
  -F "file=@acord-form.pdf"
```

---

### `POST /api/detect-acord`

Detects whether a PDF is a fillable ACORD form without extracting data.

**Request:**
```bash
curl -X POST "http://localhost:8001/api/detect-acord" \
  -F "file=@document.pdf"
```

**Response:**
```json
{
  "is_acord": true,
  "is_fillable": true,
  "confidence": "high",
  "form_type": "ACORD 25"
}
```

---

## ⚙️ Configuration

Create a `.env` file based on `.env.example` with the following variables:

| Variable | Description | Default |
|----------|-------------|---------|
| `OPENAI_API_KEY` | Your OpenAI API key | *Required* |
| `OPENAI_MODEL` | GPT model to use | `gpt-4-turbo` |
| `OPENAI_TEMPERATURE` | Model temperature (0-1) | `0` |
| `OPENAI_MAX_TOKENS` | Maximum response tokens | `4096` |
| `PDF_DPI` | OCR resolution for scanned documents | `300` |
| `MAX_PAGES` | Maximum pages to process | `50` |

---

## 📋 Supported Document Types

### ACORD Forms (Optimized Pipeline)
- ACORD 25 - Certificate of Liability Insurance
- Other fillable ACORD forms

### Universal Documents (AI Pipeline)
- Resumes / CVs
- Invoices
- Contracts
- Reports
- Letters
- Any other PDF document

---