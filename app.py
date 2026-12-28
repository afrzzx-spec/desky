import logging

import streamlit as st

st.set_page_config(page_title="desky. · PDF assistant", page_icon="📖", layout="wide")


@st.cache_resource(show_spinner="Opening your library…")
def open_store():
    from core.vector_store import Store
    return Store()


def main():
    from components.sidebar import sidebar, settings, history_panel
    from components.chat import chat
    from components.library import library
    from components.design import style
    from config.settings import AppError

    style()
    try:
        store = open_store()
        docs = store.documents()
        chats = store.history.chats()
        state = st.session_state
        if state.get("chat") not in {c["id"] for c in chats}:
            state.chat = None
        sidebar(store, chats, docs)
        if "go" in state:
            state.page = state.pop("go")
        state.setdefault("page", "Chat")
        view = st.segmented_control("Workspace", ["Chat", "Library", "History", "Settings"],
                                    key="page", label_visibility="collapsed",
                                    width="stretch", required=True)
        if "notice" in state:
            st.toast(state.pop("notice"), icon=":material/check_circle:")
        for report in state.pop("reports", []):
            st.text(report)
        if view == "Library":
            library(store, docs)
        elif view == "Settings":
            settings(store, docs)
        elif view == "History":
            history_panel(store, chats)
        else:
            chat(store, docs, chats)
    except AppError as exc:
        logging.exception("Workspace action failed")
        st.warning(str(exc))


try:
    main()
except Exception:
    logging.exception("Workspace failed")
    st.error("Could not complete this action. Check your data folder, installed packages and terminal logs.")
    if st.button("Retry"):
        st.rerun()
