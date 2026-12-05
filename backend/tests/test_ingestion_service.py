import shutil

import fitz
import pytest

from app.services.ingestion_service import IngestionService, OCRUnavailableError


class FakePage:
    def __init__(self, text=""):
        self.text = text

    def get_text(self, _kind):
        return self.text

    def get_pixmap(self, **_kwargs):
        return FakeRaster()


class FakeRaster:
    def tobytes(self, _format):
        return b"png-image"


class FakePdf:
    def __init__(self, pages):
        self.pages = pages
        self.closed = False

    def __iter__(self):
        return iter(self.pages)

    def close(self):
        self.closed = True


def test_scanned_pdf_page_uses_ocr(monkeypatch):
    pdf = FakePdf([FakePage()])
    monkeypatch.setattr(fitz, "open", lambda _path: pdf)
    monkeypatch.setattr(fitz, "Matrix", lambda *_args: object())
    monkeypatch.setattr(shutil, "which", lambda _name: "tesseract")

    import pytesseract
    from PIL import Image

    monkeypatch.setattr(Image, "open", lambda _buffer: object())
    monkeypatch.setattr(pytesseract, "image_to_string", lambda _image, lang: "Scanned text")

    documents, ocr_used = IngestionService._load_pdf("scan.pdf", "scan.pdf", True)

    assert ocr_used is True
    assert documents[0].page_content == "Scanned text"
    assert documents[0].metadata == {"source": "scan.pdf", "page": 1}
    assert pdf.closed is True


def test_scanned_pdf_requires_tesseract(monkeypatch):
    monkeypatch.setattr(fitz, "open", lambda _path: FakePdf([FakePage()]))
    monkeypatch.setattr(shutil, "which", lambda _name: None)

    with pytest.raises(OCRUnavailableError, match="Tesseract OCR is not installed"):
        IngestionService._load_pdf("scan.pdf", "scan.pdf", True)


def test_text_ingestion_registers_chunks_and_uses_injected_vector_store(tmp_path, monkeypatch):
    import app.services.ingestion_service as module

    class FakeVectorStore:
        def __init__(self):
            self.documents = []
            self.ids = []

        def add_documents(self, documents, ids):
            self.documents.extend(documents)
            self.ids.extend(ids)

    data_dir = tmp_path / "data"
    upload_dir = data_dir / "uploads"
    monkeypatch.setattr(module, "DATA_DIR", data_dir)
    monkeypatch.setattr(module, "UPLOAD_DIR", upload_dir)
    monkeypatch.setattr(module, "REGISTRY_PATH", data_dir / "documents.json")

    upload = upload_dir / "example.txt"
    upload_dir.mkdir(parents=True)
    upload.write_text("A grounded system cites evidence from each source.", encoding="utf-8")
    vector_store = FakeVectorStore()
    service = IngestionService(vector_db=vector_store, embeddings=object())
    file_hash = service.generate_file_hash(str(upload))

    record = service.ingest_file(str(upload), "example.txt", file_hash)

    assert record["filename"] == "example.txt"
    assert record["chunks_created"] == 1
    assert vector_store.ids == [f"{file_hash}:0"]
    assert vector_store.documents[0].metadata["document_id"] == file_hash
    assert service.find_by_hash(file_hash) == record

