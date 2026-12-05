# Repository guidance

## Project shape

- `frontend/app.py` is the Streamlit workspace.
- `backend/app/main.py` defines the FastAPI API.
- `backend/app/services/ingestion_service.py` handles safe uploads, PDF text extraction, optional Tesseract OCR, chunking, Chroma persistence, and the document registry.
- `backend/app/services/rag_service.py` owns retrieval, answer generation, critique, query repair, and abstention.
- `backend/app/services/embedding_service.py` provides shared Gemini embeddings.
- Persistent paths are centralized in `backend/app/config.py`; do not introduce working-directory-relative storage paths.

## Safety and data

- Never commit `.env`, provider credentials, uploaded documents, or generated vector-store files.
- Tests must use synthetic data, fake model responses, and injected vector stores; never call a live model or read a user document.
- Uploaded files are untrusted input. Preserve extension and size validation, generated storage names, and prompt instructions that treat retrieved text as data rather than instructions.
- Do not log uploaded text, prompts, API keys, or provider responses that may contain private content.

## Verification

- Backend: `cd backend && python -m pytest -q`.
- Frontend syntax: `python -m compileall -q frontend/app.py`.
- Docker Compose is the runnable integration path; keep the backend and frontend service names and the shared persistent volumes aligned.
- Tests should inject the model and vector store rather than requiring Gemini credentials, Chroma data, or OCR binaries.

