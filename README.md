# Aster — Self-Healing RAG Workspace

A document question-answering workspace that checks retrieved evidence, critiques each draft answer, repairs retrieval when needed, and refuses when it cannot verify an answer. It supports text PDFs, scanned PDFs through local Tesseract OCR, TXT, and Markdown.

> **Security notice:** A Gemini API key was present in an earlier Compose configuration. Treat it as exposed and revoke it in Google AI Studio before using this project. Never reuse it. The application now reads provider keys from environment variables.

## Capabilities

- Upload and index PDF, TXT, and Markdown sources, with a 20 MB upload limit and duplicate detection.
- Extract text from ordinary PDFs; OCR scanned pages locally with Tesseract when extraction returns no text.
- Ask multi-turn questions and receive source names, page references, relevance scores, and a visible retry trace.
- Critique every generated draft against retrieved passages; rewrite the search and retry up to a configurable limit.
- Remove indexed sources and their persisted vectors from the document library.
- Store documents and vectors in persistent Docker volumes with consistent paths.
- Protect API routes with a shared service key and optionally gate the Streamlit workspace with a password.

## Architecture

```text
Browser → Streamlit UI → FastAPI
                         ├── PDF text extraction / Tesseract OCR
                         ├── Gemini Embeddings → Chroma persistent collection
                         └── Retrieve → Generate → Critique
                                           ├── grounded → answer + sources
                                           └── weak → rewrite → retry / abstain
```

The default model settings are `gemini-2.5-flash` for generation and `gemini-embedding-001` for embeddings. Both are configurable. Extracted document text is sent to Gemini for embeddings and answer generation; do not upload material that you are not permitted to send to that provider.

## Run with Docker Compose

Requirements: Docker Desktop with Compose, and a newly created Gemini API key.

1. Copy `.env.example` to `.env`.
2. Set `GEMINI_API_KEY` to a **new** key. Set a long random `APP_API_KEY` and a separate `APP_ACCESS_PASSWORD`.
3. Start the services:

   ```bash
   docker compose up --build
   ```

4. Open the UI at `http://localhost:8501`. The API health endpoint and OpenAPI docs are at `http://localhost:8000/health` and `http://localhost:8000/docs`.

PowerShell example for generating a random service key:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

The `rag_data` and `rag_vectorstore` named volumes retain uploads, the document registry, and indexed vectors across container restarts. `docker compose down -v` deletes those volumes and their contents.

## Run without Docker

The backend still needs the Tesseract executable installed for scanned-PDF OCR. Create and activate a Python 3.11 virtual environment, then install the backend and test dependencies:

```bash
python -m venv .venv
# macOS/Linux: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt -r backend/requirements-dev.txt
```

Set `GEMINI_API_KEY` and `APP_API_KEY`, then run the API from `backend/`:

```bash
cd backend
python -m uvicorn app.main:app --reload
```

In a second terminal, install `frontend/requirements.txt`, set `BACKEND_URL=http://127.0.0.1:8000` and the same `APP_API_KEY`, then run:

```bash
cd frontend
python -m streamlit run app.py
```

For local development, `APP_ACCESS_PASSWORD` may be left empty. Configure it for any shared deployment.

## Tests

The backend tests use fake retrieval/model responses and synthetic in-memory documents; they do not need Gemini credentials or read private user documents.

```bash
cd backend
python -m pytest -q
```

GitHub Actions runs the backend tests and checks that the frontend compiles.

## API overview

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/health` | Check API, provider configuration, OCR availability, and vector-store readiness |
| `GET` | `/documents` | List indexed sources |
| `POST` | `/documents` | Upload and index a PDF, TXT, or Markdown file |
| `DELETE` | `/documents/{document_id}` | Remove a source and its vectors |
| `POST` | `/chat` | Retrieve evidence, generate, critique, and retry or abstain |

Data endpoints require the `X-App-Key` header when `APP_API_KEY` is configured. The health endpoint remains public for service checks.

## Challenge evidence

See [docs/evidence-pack.md](docs/evidence-pack.md) for the lifecycle notes, model choices, verification record, and remaining ship checklist.

## Scope and deployment notes

This is a single-workspace challenge build, not a finished multi-tenant enterprise product. The shared API key and optional workspace password are simple access gates; they are not SSO, user roles, or per-customer data isolation. A production rollout should add managed identity, tenant-scoped indexes, audit retention rules, rate limits, backups, and provider-specific privacy review.

Do not commit `.env`, uploaded documents, SQLite/vector-store files, model credentials, or generated user data. Revoke exposed credentials; deleting a secret from the latest file does not erase it from earlier Git history.

