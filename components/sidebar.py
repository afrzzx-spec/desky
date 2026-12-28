import logging
import re

import streamlit as st

from components.design import brand
from config.settings import AppError, MODEL
from core import llm
from core.embeddings import cached


def label(text):
    return re.sub(r"([\\*\[\]_\x60<>!$~])", r"\\\1", text)


def navigate(view, notice=None):
    st.session_state.go = view
    if notice:
        st.session_state.notice = notice
    st.rerun()


def open_chat(chat=None):
    st.session_state.chat = chat
    if chat is None:
        st.session_state.pop("scope_None", None)
    navigate("Chat")


@st.cache_data(ttl=30, show_spinner=False)
def status():
    try:
        llm.check()
    except Exception as exc:
        logging.warning("Local model check failed: %s", exc)
        return str(exc) if isinstance(exc, AppError) else "Unexpected Ollama response."


def sidebar(store, chats, docs):
    with st.sidebar:
        brand()
        if st.button("New chat", icon=":material/add:", type="primary", width="stretch"):
            open_chat()
        if st.button(f"Library  ·  {len(docs)} PDFs", icon=":material/folder_open:", width="stretch"):
            navigate("Library")
        st.space("small")
        st.caption("RECENT CONVERSATIONS")
        if not chats:
            st.caption("Your first question starts a saved chat.")
        for item in chats[:7]:
            if st.button(label(item["title"][:32]), key="recent"+item["id"], width="stretch",
                         icon=":material/chat_bubble_outline:",
                         type="secondary" if item["id"] == st.session_state.chat else "tertiary"):
                open_chat(item["id"])
        if len(chats) > 7 and st.button("All conversations"):
            navigate("History")
        st.divider()
        if status():
            st.badge("Ollama unavailable", color="orange", icon=":material/error:")
        else:
            st.badge("Ollama connected", color="green", icon=":material/check_circle:")
        st.caption(MODEL)
        if st.button("Model settings", icon=":material/tune:", width="stretch"):
            navigate("Settings")


def settings(store, docs):
    st.title("Model settings")
    with st.container(border=True):
        st.subheader("Ollama")
        st.caption(f"{MODEL}   ·   4,096 context tokens   ·   1 request at a time")
        if st.button("Check connection", icon=":material/refresh:"):
            status.clear()
            st.rerun()
        if status():
            st.warning(status())
        else:
            st.success("Local model connected")
        prefs = store.history.settings()
        with st.form("generation", border=False):
            temp = st.slider("Temperature", 0.0, 0.8, prefs.get("temperature", 0.2), 0.05,
                             help="Lower values favor more consistent answers.")
            top = st.slider("Top-p", 0.1, 1.0, prefs.get("top_p", 0.9), 0.05)
            length = st.select_slider("Maximum answer tokens", [256, 384, 512],
                                      value=prefs.get("num_predict", 512))
            if st.form_submit_button("Save settings", type="primary"):
                store.history.configure(temperature=temp, top_p=top, num_predict=length)
                st.toast("Settings saved")
    with st.container(border=True):
        st.subheader("Document search")
        missing = sum(not d["semantic"] for d in docs)
        st.write(f"{len(docs) - missing} of {len(docs)} PDFs have semantic search.")
        st.caption("Keyword search runs locally. MiniLM adds meaning-based matches using CPU embeddings and ChromaDB.")
        if missing or not cached():
            st.info("Setup downloads MiniLM if needed and indexes existing PDFs locally. Only model files are downloaded.")
            if st.button("Enable semantic search", icon=":material/download:"):
                with st.spinner("Loading MiniLM and indexing documents…"):
                    store.enable_semantic()
                navigate("Settings", "Semantic search enabled")
        else:
            st.badge("MiniLM available", color="green")


def history_panel(store, chats):
    st.title("Chat history")
    if st.button("Start a new chat", icon=":material/add:", type="primary"):
        open_chat()
    if not chats:
        st.info("Ask your first question to start a conversation.")
        return
    search = st.text_input("Search titles", placeholder="Find a conversation").strip().casefold()
    results = [c for c in chats if search in c["title"].casefold()]
    if not results:
        st.info("No matching conversations.")
    for item in results:
        key = item["id"]
        with st.container(border=True):
            if st.button(label(item["title"]), key="open"+key, icon=":material/chat:"):
                open_chat(key)
            st.caption("Last updated " + item["updated"][:16] + " UTC")
            with st.expander("Manage conversation"):
                title = st.text_input("Title", item["title"], key="title"+key, max_chars=80)
                if st.button("Rename", key="rename"+key):
                    store.history.rename(key, title)
                    navigate("History", "Title saved")
                confirm = st.checkbox("Permanently delete this conversation", key="clear"+key)
                if st.button("Delete conversation", key="delete"+key, disabled=not confirm):
                    store.history.delete_chat(key)
                    navigate("History", "Conversation deleted")
