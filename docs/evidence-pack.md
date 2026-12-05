# Codex evidence pack — Aster Self-Healing RAG

This document records the project lifecycle for the Build with Codex challenge.

## 1. Understand

- **Problem:** Basic document RAG can return a confident answer after retrieving weak or contradictory passages.
- **User:** A person who needs to ask questions over PDFs and inspect the evidence behind the answer.
- **Outcome:** Show source/page references, retry when retrieval or answer grounding is weak, and abstain when evidence is insufficient.
- **Data boundary:** Uploaded source text is sent to Google Gemini for embedding and generation; users must have permission to use that provider for their documents.

## 2. Plan

- Streamlit provides the workspace, source library, and visible verification trace.
- FastAPI validates uploads and chat requests.
- PyMuPDF extracts PDF text; Tesseract OCR handles image-only pages.
- Gemini Embedding produces vectors; Chroma persists the collection.
- Gemini Flash generates and critiques answers; failed critique triggers query repair within a bounded retry budget.
- Docker Compose provides a repeatable runnable release with persistent data volumes.

## 3. Build

- Added an evidence-centered Streamlit interface with source cards, OCR status, document management, and retry trace.
- Replaced the disabled self-healing branch with a bounded retrieve → generate → critique → rewrite/retry flow.
- Added OCR fallback for scanned PDF pages and TXT/Markdown ingestion.
- Centralized persistent paths, added input limits, generated storage names, duplicate detection, deletion, API-key protection, and optional UI password gating.
- Removed a hard-coded credential from the local Compose file, removed the bundled vector database artifact, and reset the seeded document registry in this working copy.

## 4. Test

- Backend unit tests use synthetic documents and fake vector/model responses; no live Gemini key is used.
- **Backend tests:** GitHub Actions ran `python -m pytest -q` successfully: 10 passed in [run 47540402416](https://github.com/laxmankalyani26/self-healing-rag/actions/runs/47540402416).
- **Frontend check:** the same workflow completed `python -m compileall -q app.py` successfully.
- **Local syntax check:** `python -m compileall -q backend/app backend/tests frontend/app.py` passed.
- **Container verification:** Docker is unavailable in this build environment, so `docker compose up --build` has not been exercised.

## 5. Review

- Review found a provider credential committed in the earlier Compose file. It must be revoked and replaced; changing the current file does not remove it from Git history.
- Review also found the README described a local Ollama model while the implementation used Gemini, the self-healing branch was commented out, and ingestion/retrieval used different relative Chroma paths.
- The new single-workspace password and API key gates are deployment controls, not SSO or multi-tenant isolation.

## 6. Document

- Setup, OCR requirements, data flow, provider behavior, API endpoints, test commands, and production limitations are in the repository README.
- `AGENTS.md` records repository architecture, data boundaries, safety rules, and verification commands.

## 7. Ship

- **Public repository:** `https://github.com/laxmankalyani26/self-healing-rag`
- **Runnable setup:** Docker Compose instructions are provided in the README. The container build still needs a real-machine run before describing it as runtime-verified.
- **Live URL:** pending deployment and provider-secret setup.
- **Credential rotation:** pending owner action in Google AI Studio before any deployment. A new key must be stored as a deployment secret and must never be committed.
- **Repository update:** the work was committed to the existing public repository, preserving its history; the current branch no longer contains the generated vector-store database or the hard-coded provider key.

## 8. Automate

- `.github/workflows/ci.yml` runs backend tests on pushes and pull requests and checks frontend Python compilation.
- Potential next automation: deploy only after CI passes, with Gemini and application credentials stored as deployment secrets.

## Models and tools used

- **Coding assistant:** Codex, runtime model label GPT-6. The UI’s reasoning-effort setting was not exposed in this environment; record the displayed setting before submission if the form requires it.
- **Generation and critique:** Gemini 2.5 Flash by default, configurable with `GEMINI_MODEL`.
- **Embeddings:** Gemini Embedding (`gemini-embedding-001`) by default, configurable with `GEMINI_EMBEDDING_MODEL`.
- **OCR:** Tesseract OCR, invoked locally by the backend only when a PDF page has no extractable text.

