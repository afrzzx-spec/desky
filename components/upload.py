import logging
import streamlit as st
from config.settings import AppError
from core.embeddings import cached


def upload(store):
    with st.form("upload", clear_on_submit=True, border=True):
        files = st.file_uploader("Add study materials", type=["pdf"], accept_multiple_files=True)
        if not cached():
            st.caption("Keyword search is ready. Enable semantic search in Settings to add MiniLM.")
        submitted = st.form_submit_button("Index PDFs", type="primary", icon=":material/add:")
    if not submitted:
        return
    if not files:
        st.info("Choose a PDF first.")
        return
    progress = st.progress(0)
    messages = []
    for index, file in enumerate(files, 1):
        try:
            with st.spinner(f"Indexing PDF {index} of {len(files)}…"):
                added = store.index(file.name, file.getvalue())
            messages.append(("Indexed · " if added else "Already indexed · ") + file.name)
        except Exception as exc:
            logging.exception("PDF indexing failed")
            reason = str(exc) if isinstance(exc, AppError) else "Indexing failed. Check disk space, permissions and the terminal log."
            messages.append(file.name + " — " + reason)
        progress.progress(index / len(files))
    progress.empty()
    st.session_state.reports = messages
    st.rerun()
