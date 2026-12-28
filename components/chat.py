from html import escape
import logging

import streamlit as st
from components.design import welcome
from components.sidebar import label, open_chat
from components.upload import upload
from config.settings import AppError
from rag.pipeline import ask


def show_turn(turn):
    st.html(f'<div class="question">{escape(turn["question"])}</div>')
    with st.chat_message("assistant", avatar=":material/auto_stories:"):
        st.text(turn["answer"])
        sources = turn["sources"]
        st.caption(f"{turn['mode']} search  ·  {len(sources)} cited passages")
        for source in sources:
            title = f"{source['filename']}  ·  Page {source['page']}"
            with st.expander(label(title), icon=":material/description:"):
                if "text" in source:
                    st.text(source["text"])
                    st.caption("Document ID " + source["document_id"][:8])
                else:
                    st.caption("PDF removed. The original excerpt is no longer stored.")


def chat(store, docs, chats):
    state = st.session_state
    chat_id = state.chat
    history = store.history.turns(chat_id) if chat_id else []
    if history:
        st.subheader(label(next(c["title"] for c in chats if c["id"] == chat_id)))
        if st.button("New conversation", icon=":material/add:"):
            open_chat()
    else:
        welcome(bool(docs))
    if not docs and not history:
        upload(store)
        return

    items = {d["id"]: d for d in docs}
    if docs:
        key = "scope_" + str(chat_id)
        if "focus_pdf" in state:
            state[key] = [state.pop("focus_pdf")]
        elif key not in state and chat_id:
            state[key] = store.history.scope(chat_id)
        if key in state:
            valid = [d for d in state[key] if d in items]
            if valid != state[key]:
                state[key] = valid
                st.warning("A previously selected PDF was removed. Check the search selection below.")
        selected = st.multiselect("Search in", list(items), key=key,
                                  format_func=lambda k: items[k]["name"] + " · " + k[:8],
                                  placeholder=f"All documents ({len(items)})")
        active = [items[k] for k in selected] if selected else docs
        mode = "Hybrid" if all(d["semantic"] for d in active) else (
            "Mixed" if any(d["semantic"] for d in active) else "Keyword")
        if mode != "Hybrid":
            st.caption(f"{mode} search · Enable MiniLM in Settings for semantic matches across all PDFs.")
        else:
            st.caption("Hybrid search · MiniLM and keyword matches")
    else:
        st.info("Open Library to add PDFs before asking another question.")

    for turn in history:
        show_turn(turn)
    question = st.chat_input("Ask about your PDFs…", max_chars=768, disabled=not docs)
    if question:
        st.html(f'<div class="question">{escape(question)}</div>')
        try:
            with st.spinner("Searching your PDFs and checking sources…"):
                previous = history[-1]["question"] if history else ""
                answer, sources = ask(store, question, selected, previous, store.history.settings())
                with store.lock:
                    available = {d["id"] for d in store.documents()}
                    if any(s["document_id"] not in available for s in sources):
                        raise AppError("The source library changed. Ask again.")
                    state.chat = store.history.save(chat_id, question, answer, sources, mode, selected)
            if chat_id is None:
                state["scope_" + state.chat] = selected
            st.rerun()
        except Exception as exc:
            logging.exception("Question failed")
            st.error(str(exc) if isinstance(exc, AppError) else
                     "Could not answer. Check the local database and Ollama logs.")
