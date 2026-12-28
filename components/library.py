import streamlit as st
from components.sidebar import navigate
from components.upload import upload


def library(store, docs):
    st.title("Document library")
    st.caption("Stored on this computer · Text PDFs up to 50 MB each")
    upload(store)
    docs = store.documents()
    if not docs:
        st.info("Add a PDF to start building your library. Scanned pages need OCR.")
        return
    st.subheader(f"Indexed PDFs · {len(docs)}")
    search = st.text_input("Search documents", placeholder="Filter by filename").strip().casefold()
    matches = [d for d in docs if search in d["name"].casefold()]
    if not matches:
        st.info("No matching PDFs.")
    for doc in matches:
        key = doc["id"]
        with st.container(border=True):
            st.text(doc["name"])
            mode = "Hybrid" if doc["semantic"] else "Keyword"
            st.caption(f"{mode}  ·  {doc['chunks']} passages  ·  {doc['size']/1024:,.1f} KB  ·  ID {key[:8]}")
            if st.button("Ask this PDF", icon=":material/chat:", key="ask"+key):
                st.session_state.chat = None
                st.session_state.focus_pdf = key
                navigate("Chat")
            with st.expander("Remove PDF"):
                st.caption("Removes the local PDF, search entries and saved excerpts. Past questions, answers and page references remain.")
                sure = st.checkbox("Remove this document permanently", key="sure"+key)
                if st.button("Delete PDF", key="remove"+key, disabled=not sure, icon=":material/delete:"):
                    store.delete(key)
                    navigate("Library", "PDF removed")
