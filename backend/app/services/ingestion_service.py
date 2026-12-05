"""Safe document ingestion, OCR fallback, and persistent document registry."""

import hashlib
import json
import os
import shutil
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from typing import Dict, List, Optional

from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.config import CHUNK_OVERLAP, CHUNK_SIZE, DATA_DIR, REGISTRY_PATH, UPLOAD_DIR, VECTORSTORE_DIR
from app.services.embedding_service import get_embeddings


class OCRUnavailableError(RuntimeError):
    """Raised when scanned-PDF OCR is requested without the Tesseract engine."""


class IngestionService:
    def __init__(self, vector_db=None, embeddings=None):
        self._vector_db = vector_db
        self._embeddings = embeddings

    @property
    def vector_db(self):
        if self._vector_db is None:
            VECTORSTORE_DIR.mkdir(parents=True, exist_ok=True)
            self._vector_db = Chroma(
                collection_name="self_healing_rag",
                persist_directory=str(VECTORSTORE_DIR),
                embedding_function=self.embeddings,
            )
        return self._vector_db

    @property
    def embeddings(self):
        if self._embeddings is None:
            self._embeddings = get_embeddings()
        return self._embeddings

    @staticmethod
    def generate_file_hash(file_path: str) -> str:
        hasher = hashlib.sha256()
        with open(file_path, "rb") as source:
            for block in iter(lambda: source.read(1024 * 1024), b""):
                hasher.update(block)
        return hasher.hexdigest()

    def load_registry(self) -> List[Dict]:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        if not REGISTRY_PATH.exists():
            self.save_registry([])
        with REGISTRY_PATH.open("r", encoding="utf-8") as registry_file:
            content = json.load(registry_file)
        if not isinstance(content, list):
            raise ValueError("Document registry is invalid")
        return content

    def save_registry(self, registry: List[Dict]) -> None:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        temporary_path = REGISTRY_PATH.with_suffix(".tmp")
        with temporary_path.open("w", encoding="utf-8") as registry_file:
            json.dump(registry, registry_file, indent=2)
        os.replace(temporary_path, REGISTRY_PATH)

    def find_by_hash(self, file_hash: str) -> Optional[Dict]:
        return next(
            (document for document in self.load_registry() if document.get("file_hash") == file_hash),
            None,
        )

    def document_exists(self, file_hash: str) -> bool:
        return self.find_by_hash(file_hash) is not None

    @staticmethod
    def _load_pdf(file_path: str, filename: str, ocr_enabled: bool):
        import fitz

        pages = []
        ocr_used = False
        pdf = fitz.open(file_path)
        try:
            for page_number, page in enumerate(pdf, start=1):
                text = page.get_text("text").strip()
                if not text and ocr_enabled:
                    if not shutil.which("tesseract"):
                        raise OCRUnavailableError(
                            "This PDF appears scanned, but Tesseract OCR is not installed. "
                            "Use the Docker image or install Tesseract and retry."
                        )
                    import pytesseract
                    from PIL import Image

                    raster = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
                    image = Image.open(BytesIO(raster.tobytes("png")))
                    text = pytesseract.image_to_string(image, lang="eng").strip()
                    ocr_used = True
                if text:
                    pages.append(
                        Document(
                            page_content=text,
                            metadata={"source": filename, "page": page_number},
                        )
                    )
        finally:
            pdf.close()
        return pages, ocr_used

    @staticmethod
    def _load_text(file_path: str, filename: str):
        text = Path(file_path).read_text(encoding="utf-8", errors="replace").strip()
        return [Document(page_content=text, metadata={"source": filename, "page": 1})] if text else []

    def ingest_file(self, file_path: str, filename: str, file_hash: str, ocr_enabled: bool = True):
        extension = Path(filename).suffix.lower()
        if extension == ".pdf":
            documents, ocr_used = self._load_pdf(file_path, filename, ocr_enabled)
        elif extension in {".txt", ".md"}:
            documents, ocr_used = self._load_text(file_path, filename), False
        else:
            raise ValueError("Supported document types are PDF, TXT, and Markdown")

        if not documents:
            raise ValueError("No readable text was found in this document")

        splitter = RecursiveCharacterTextSplitter(
            chunk_size=CHUNK_SIZE,
            chunk_overlap=CHUNK_OVERLAP,
            add_start_index=True,
        )
        chunks = splitter.split_documents(documents)
        for chunk in chunks:
            chunk.metadata.update({"document_id": file_hash, "file_hash": file_hash})

        ids = [f"{file_hash}:{index}" for index in range(len(chunks))]
        self.vector_db.add_documents(chunks, ids=ids)

        record = {
            "document_id": file_hash,
            "filename": filename,
            "file_hash": file_hash,
            "storage_name": Path(file_path).name,
            "chunks_created": len(chunks),
            "ocr_used": ocr_used,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        registry = self.load_registry()
        registry.append(record)
        self.save_registry(registry)
        return record

    def list_documents(self):
        return self.load_registry()

    def remove_document(self, document_id: str):
        registry = self.load_registry()
        record = next((item for item in registry if item.get("document_id") == document_id), None)
        if record is None:
            return False

        self.vector_db.delete(where={"document_id": document_id})
        self.save_registry([item for item in registry if item.get("document_id") != document_id])

        storage_name = record.get("storage_name", "")
        if storage_name and Path(storage_name).name == storage_name:
            (UPLOAD_DIR / storage_name).unlink(missing_ok=True)
        return True

