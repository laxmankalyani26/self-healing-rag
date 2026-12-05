"""FastAPI endpoints for evidence-grounded chat and document management."""

import hashlib
import logging
import os
import re
import secrets
import shutil
from pathlib import Path

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, UploadFile

from app.config import MAX_UPLOAD_BYTES, UPLOAD_DIR, VECTORSTORE_DIR
from app.models.chat_models import ChatRequest
from app.services.ingestion_service import IngestionService, OCRUnavailableError
from app.services.rag_service import RAGService

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger("self_healing_rag")

app = FastAPI(
    title="Self-Healing RAG API",
    description="Document-grounded question answering with OCR and evidence repair retries.",
    version="1.0.0",
)
rag_service = RAGService()
ingestion_service = IngestionService()
ALLOWED_EXTENSIONS = {".pdf", ".txt", ".md"}
DOCUMENT_ID_PATTERN = re.compile(r"^[a-f0-9]{64}$")


def require_app_key(x_app_key: str = Header(default="")):
    expected = os.getenv("APP_API_KEY", "").strip()
    if not expected:
        raise HTTPException(status_code=503, detail="Application API key is not configured")
    if not secrets.compare_digest(x_app_key, expected):
        raise HTTPException(status_code=401, detail="Invalid application API key")


@app.get("/health")
def health_check():
    return {
        "status": "ok",
        "provider_configured": bool(os.getenv("GEMINI_API_KEY", "").strip()),
        "ocr_available": shutil.which("tesseract") is not None,
        "vector_store_ready": VECTORSTORE_DIR.exists(),
    }


@app.get("/documents", dependencies=[Depends(require_app_key)])
def list_documents():
    return {"documents": ingestion_service.list_documents()}


@app.post("/documents", dependencies=[Depends(require_app_key)])
async def upload_document(file: UploadFile = File(...), ocr_enabled: bool = Form(default=True)):
    # Normalize both POSIX and Windows separators before retaining the display name.
    filename = (file.filename or "").replace("\\", "/").rsplit("/", 1)[-1]
    extension = Path(filename).suffix.lower()
    if not filename or extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=415, detail="Upload a PDF, TXT, or Markdown file")

    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if not content:
        raise HTTPException(status_code=400, detail="The uploaded file is empty")
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="The file exceeds the 20 MB upload limit")

    file_hash = hashlib.sha256(content).hexdigest()
    existing = ingestion_service.find_by_hash(file_hash)
    if existing:
        return {"message": "Document already indexed", "document": existing, "duplicate": True}

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    storage_name = f"{file_hash}{extension}"
    file_path = UPLOAD_DIR / storage_name
    file_path.write_bytes(content)
    try:
        document = ingestion_service.ingest_file(
            str(file_path), filename, file_hash, ocr_enabled=ocr_enabled
        )
    except OCRUnavailableError as error:
        file_path.unlink(missing_ok=True)
        raise HTTPException(status_code=503, detail=str(error)) from error
    except ValueError as error:
        file_path.unlink(missing_ok=True)
        raise HTTPException(status_code=422, detail=str(error)) from error
    except Exception as error:
        file_path.unlink(missing_ok=True)
        logger.exception("Document ingestion failed")
        raise HTTPException(status_code=500, detail="Document ingestion failed") from error

    return {"message": "Document indexed", "document": document, "duplicate": False}


@app.delete("/documents/{document_id}", dependencies=[Depends(require_app_key)])
def delete_document(document_id: str):
    if not DOCUMENT_ID_PATTERN.fullmatch(document_id):
        raise HTTPException(status_code=400, detail="Invalid document id")
    try:
        removed = ingestion_service.remove_document(document_id)
    except Exception as error:
        logger.exception("Document removal failed")
        raise HTTPException(status_code=500, detail="Document removal failed") from error
    if not removed:
        raise HTTPException(status_code=404, detail="Document not found")
    return {"message": "Document removed", "document_id": document_id}


@app.post("/chat", dependencies=[Depends(require_app_key)])
def chat(request: ChatRequest):
    try:
        return rag_service.ask_question(request.query, request.chat_history)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except Exception as error:
        logger.exception("Chat request failed")
        if "GEMINI_API_KEY" in str(error):
            raise HTTPException(status_code=503, detail=str(error)) from error
        raise HTTPException(status_code=502, detail="The RAG request could not be completed") from error

