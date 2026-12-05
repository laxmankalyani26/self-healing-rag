"""Streamlit workspace for document ingestion and evidence-checked chat."""

import html
import os
import secrets

import requests
import streamlit as st

st.set_page_config(
    page_title="Aster | Self-Healing RAG",
    page_icon="✦",
    layout="wide",
    initial_sidebar_state="expanded",
)

BACKEND_URL = os.getenv("BACKEND_URL", "http://127.0.0.1:8000").rstrip("/")
API_HEADERS = {"X-App-Key": os.getenv("APP_API_KEY", "")}
TIMEOUT_SECONDS = 90

st.markdown(
    """
    <style>
    :root { --ink:#17243a; --muted:#64748b; --line:#e4eaf2; --paper:#f7f9fc; --blue:#4968e8; --teal:#1e9b91; }
    html, body, [class*="css"] { font-family:Inter,ui-sans-serif,system-ui,-apple-system,'Segoe UI',sans-serif; color:var(--ink); }
    .stApp { background:linear-gradient(135deg,#f7f9fc 0%,#f3f6fb 52%,#f7f8ff 100%); }
    [data-testid="stSidebar"] { background:#101b2e; border-right:1px solid #23314a; }
    [data-testid="stSidebar"] * { color:#e7edf8; }
    [data-testid="stSidebar"] h1,[data-testid="stSidebar"] h2 { font-family:Inter,ui-sans-serif,system-ui,-apple-system,'Segoe UI',sans-serif; }
    .hero { padding:1.45rem 1.7rem; border:1px solid #e2e8f0; border-radius:18px;
      background:linear-gradient(115deg,#ffffff 0%,#f4f7ff 70%,#eefaf8 100%); margin-bottom:1.2rem; }
    .eyebrow { color:#5268cc; font-size:.76rem; font-weight:700; letter-spacing:.12em; text-transform:uppercase; }
    .hero h1 { margin:.25rem 0 .2rem; font:800 2rem Inter,ui-sans-serif,system-ui,sans-serif; letter-spacing:-.04em; }
    .hero p { color:var(--muted); margin:0; font-size:.98rem; }
    .metric { padding:1rem 1.1rem; border:1px solid var(--line); border-radius:14px; background:#fff; min-height:98px; }
    .metric-label { color:var(--muted); font-size:.78rem; font-weight:600; text-transform:uppercase; letter-spacing:.06em; }
    .metric-value { font:700 1.35rem Inter,ui-sans-serif,system-ui,sans-serif; margin-top:.25rem; }
    .source-card { padding:.65rem .8rem; margin:.3rem 0; background:#fff; border:1px solid var(--line); border-radius:10px; }
    .status-good { color:#138477; font-weight:700; }
    .status-warn { color:#b45309; font-weight:700; }
    .stButton>button { border-radius:10px; font-weight:600; }
    .stButton>button[kind="primary"] { background:var(--blue); border-color:var(--blue); }
    section[data-testid="stSidebar"] .stButton>button { background:#263652; border-color:#344765; }
    </style>
    """,
    unsafe_allow_html=True,
)


def api_get(path):
    return requests.get(f"{BACKEND_URL}{path}", headers=API_HEADERS, timeout=10)


def require_ui_access():
    expected = os.getenv("APP_ACCESS_PASSWORD", "")
    if not expected:
        return
    if st.session_state.get("authenticated"):
        return
    st.title("Aster workspace")
    with st.form("access-gate"):
        password = st.text_input("Workspace password", type="password")
        submitted = st.form_submit_button("Continue", type="primary")
    if submitted:
        if secrets.compare_digest(password, expected):
            st.session_state.authenticated = True
            st.rerun()
        st.error("The password was not accepted.")
    st.stop()


def render_sources(sources):
    if not sources:
        st.caption("No source passages were strong enough to cite.")
        return
    for source in sources:
        filename = html.escape(str(source.get("source") or "Document"))
        page = source.get("page")
        relevance = source.get("relevance")
        location = f" · page {page}" if page else ""
        score = f" · match {float(relevance):.0%}" if relevance is not None else ""
        st.markdown(
            f'<div class="source-card">📄 <strong>{filename}</strong>{location}{score}</div>',
            unsafe_allow_html=True,
        )


require_ui_access()

with st.sidebar:
    st.markdown("# ✦ Aster")
    st.caption("Evidence-grounded knowledge workspace")
    st.divider()
    st.markdown("### Add a source")
    uploaded_file = st.file_uploader(
        "PDF, text, or Markdown",
        type=["pdf", "txt", "md"],
        help="Scanned PDF pages are OCR processed when text extraction finds no text.",
    )
    ocr_enabled = st.checkbox("Enable OCR for scanned PDFs", value=True)
    if st.button("Index document", type="primary", use_container_width=True, disabled=uploaded_file is None):
        try:
            with st.spinner("Extracting, OCR checking, and indexing your document…"):
                response = requests.post(
                    f"{BACKEND_URL}/documents",
                    files={"file": (uploaded_file.name, uploaded_file.getvalue())},
                    data={"ocr_enabled": str(ocr_enabled).lower()},
                    headers=API_HEADERS,
                    timeout=TIMEOUT_SECONDS,
                )
            if response.ok:
                result = response.json()
                document = result.get("document", {})
                st.success(result.get("message", "Document indexed"))
                st.caption(
                    f"{document.get('chunks_created', 0)} passages · "
                    f"OCR {'used' if document.get('ocr_used') else 'not needed'}"
                )
            else:
                st.error(response.json().get("detail", response.text))
        except requests.RequestException as error:
            st.error(f"Could not reach the document service: {error}")

    st.divider()
    try:
        health_response = api_get("/health")
        health = health_response.json() if health_response.ok else {}
        if health.get("status") == "ok":
            st.markdown('<span class="status-good">● API online</span>', unsafe_allow_html=True)
            if not health.get("provider_configured"):
                st.warning("Gemini key is not configured. Add it to the backend environment.")
            if not health.get("ocr_available"):
                st.info("Tesseract is unavailable; scanned PDFs need OCR-enabled deployment.")
        else:
            st.markdown('<span class="status-warn">● API not ready</span>', unsafe_allow_html=True)
    except requests.RequestException:
        st.markdown('<span class="status-warn">● API offline</span>', unsafe_allow_html=True)
    st.caption(f"Backend: {BACKEND_URL}")


st.markdown(
    """
    <div class="hero">
      <div class="eyebrow">Self-Healing RAG · Document intelligence</div>
      <h1>Answers you can trace back to evidence.</h1>
      <p>Upload source material, ask a question, and inspect the retrieval and grounding checks behind each response.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

try:
    response = api_get("/documents")
    documents = response.json().get("documents", []) if response.ok else []
except requests.RequestException:
    documents = []

total_chunks = sum(int(document.get("chunks_created", 0)) for document in documents)
ocr_count = sum(bool(document.get("ocr_used")) for document in documents)
metric_columns = st.columns(3)
for column, label, value in zip(
    metric_columns,
    ["Indexed documents", "Searchable passages", "OCR processed"],
    [len(documents), total_chunks, ocr_count],
):
    with column:
        st.markdown(
            f'<div class="metric"><div class="metric-label">{label}</div>'
            f'<div class="metric-value">{value}</div></div>',
            unsafe_allow_html=True,
        )

chat_tab, library_tab = st.tabs(["Ask & verify", "Document library"])

with chat_tab:
    if "messages" not in st.session_state:
        st.session_state.messages = []

    if not st.session_state.messages:
        st.info("Start by indexing a document, then ask a question about its contents.")

    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            if message["role"] == "assistant":
                with st.expander("Evidence and verification trace", expanded=False):
                    render_sources(message.get("sources", []))
                    for step in message.get("trace", []):
                        reason = f" — {step['reason']}" if step.get("reason") else ""
                        st.caption(f"Attempt {step.get('attempt')}: {step.get('stage')} · {step.get('result')}{reason}")

    query = st.chat_input("Ask a question grounded in your documents")
    if query:
        prior_messages = list(st.session_state.messages)
        st.session_state.messages.append({"role": "user", "content": query})
        with st.chat_message("user"):
            st.markdown(query)
        with st.chat_message("assistant"):
            with st.spinner("Retrieving evidence and checking the draft…"):
                try:
                    result = requests.post(
                        f"{BACKEND_URL}/chat",
                        json={"query": query, "chat_history": prior_messages[-16:]},
                        headers=API_HEADERS,
                        timeout=TIMEOUT_SECONDS,
                    )
                    if not result.ok:
                        answer = result.json().get("detail", "The answer service returned an error.")
                        message = {"role": "assistant", "content": answer, "sources": [], "trace": []}
                    else:
                        data = result.json()
                        message = {
                            "role": "assistant",
                            "content": data.get("answer", "No answer returned."),
                            "sources": data.get("sources", []),
                            "trace": data.get("trace", []),
                        }
                    st.markdown(message["content"])
                    if message["sources"]:
                        render_sources(message["sources"])
                    if message["trace"]:
                        st.caption(f"{data.get('retry_count', 0)} retrieval repair(s) · {data.get('status', 'complete')}")
                except requests.RequestException as error:
                    message = {
                        "role": "assistant",
                        "content": f"The answer service could not be reached: {error}",
                        "sources": [],
                        "trace": [],
                    }
                    st.error(message["content"])
        st.session_state.messages.append(message)
        st.rerun()

with library_tab:
    st.subheader("Your indexed sources")
    if not documents:
        st.caption("No documents indexed yet. Add a file from the left panel to begin.")
    for document in documents:
        with st.container(border=True):
            left, right = st.columns([5, 1])
            with left:
                st.text(document.get("filename", "Document"))
                st.caption(
                    f"{document.get('chunks_created', 0)} passages · "
                    f"{'OCR used' if document.get('ocr_used') else 'text extracted'} · "
                    f"{document.get('created_at', '')[:10]}"
                )
            with right:
                if st.button("Remove", key=f"remove-{document.get('document_id')}"):
                    try:
                        deleted = requests.delete(
                            f"{BACKEND_URL}/documents/{document['document_id']}",
                            headers=API_HEADERS,
                            timeout=20,
                        )
                        if deleted.ok:
                            st.success("Source removed")
                            st.rerun()
                        st.error(deleted.json().get("detail", "Could not remove the source"))
                    except requests.RequestException as error:
                        st.error(f"Could not reach the document service: {error}")

