import os
import sys
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pymupdf
from streamlit.testing.v1 import AppTest
from transformers import BertTokenizer

from config.settings import AppError
from core.pdf_processor import pages
from core.text_chunker import chunks
from core.vector_store import Store
from rag.pipeline import ask, UNKNOWN


def pdf(*lines):
    with pymupdf.open() as document:
        for line in lines:
            document.new_page().insert_text((50, 60), line)
        return document.tobytes()


class TestEncoder:
    """Deterministic test vectors only. Never imported by the app."""
    max_seq_length = 256
    tokenizer = BertTokenizer(vocab={"[PAD]":0, "[UNK]":1, "[CLS]":2, "[SEP]":3, "[MASK]":4, "word":5})

    def encode(self, texts, **kwargs):
        return np.array([[float("library" in t.lower()), float("lab" in t.lower()),
                          0.01] for t in texts], dtype="float32")


class DayOne(unittest.TestCase):
    def test_pages(self):
        self.assertEqual(list(pages("A.pdf", pdf("one", "", "three"))),
                         [("A.pdf", 1, "one"), ("A.pdf", 3, "three")])

    def test_invalid(self):
        for data in [b"", b"html", b"%PDF-bad", pdf("")]:
            with self.assertRaises(AppError):
                list(pages("bad.pdf", data))

    def test_chunks(self):
        parts = list(chunks(("A.pdf", 3, "word " * 510), "abc", TestEncoder()))
        self.assertEqual([len(t.split()) for t, _ in parts], [254, 254, 102])
        self.assertEqual(len({m["chunk_id"] for _, m in parts}), 3)

    @patch("core.vector_store.cached", return_value=True)
    @patch("core.vector_store.get_model", return_value=TestEncoder())
    @patch("core.llm.check")
    @patch("rag.pipeline.generate", return_value={"answer": "Nine.", "sources": [1]})
    def test_ui(self, generate, check, model, cached):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            store = Store(Path(folder))
            with patch("core.vector_store.Store", return_value=store):
                app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"),
                                        default_timeout=60).run()
                self.assertFalse(app.exception or app.error)
                with self.assertRaises(AppError):
                    ask(store, "library")
                notes = pdf("", "The library opens at nine.")
                upload = app.get("file_uploader")[0]
                upload.upload("A.pdf", notes, "application/pdf")
                upload.upload("B.pdf", pdf("Lab class"), "application/pdf")
                next(b for b in app.button if b.label == "Index PDFs").click().run()
                self.assertFalse(app.error or app.exception)
                self.assertEqual(store.db.count(), 2)
                self.assertFalse(store.index("copy.pdf", notes))
                app.chat_input[0].set_value("When does the library open?").run()
                self.assertIn("A.pdf  ·  Page 2", [t.label for t in app.expander])
                self.assertEqual(store.history.turns(store.history.chats()[0]["id"])[0]["answer"], "Nine.")
                self.assertEqual(ask(store, "weather"), (UNKNOWN, []))
                generate.return_value = {"answer": "wrong", "sources": [9]}
                self.assertEqual(ask(store, "library"), (UNKNOWN, []))

    def test_restart(self):
        with tempfile.TemporaryDirectory() as folder:
            code = ("from pathlib import Path; from core.vector_store import Store; "
                    f"store = Store(Path({folder!r})); ")
            subprocess.run([sys.executable, "-c", code +
                "store.db.upsert(ids=['a'], embeddings=[[1.,0.]], documents=['notes']); "
                "store.history.save(None, 'topic', 'notes', [], 'Keyword')"], check=True)
            subprocess.run([sys.executable, "-c", code +
                "assert store.db.get()['documents'] == ['notes']; "
                "assert store.history.turns(store.history.chats()[0]['id'])[0]['answer']=='notes'"], check=True)

    @unittest.skipUnless(os.getenv("RUN_LIVE") == "1", "requires a running local Ollama and Qwen")
    def test_live(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            store = Store(Path(folder))
            import streamlit as st
            st.cache_resource.clear()
            self.addCleanup(st.cache_resource.clear)
            with patch("core.vector_store.Store", return_value=store):
                app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"),
                                        default_timeout=240).run()
                app.get("file_uploader")[0].upload("Study.pdf", pdf("The lab is upstairs.", "",
                                                    "The library opens at 9 am."), "application/pdf")
                next(b for b in app.button if b.label == "Index PDFs").click().run()
                self.assertFalse(app.exception or app.error)
                app.chat_input[0].set_value("What time does the library open?").run()
                self.assertFalse(app.exception or app.error)
                self.assertIn("Study.pdf  ·  Page 3", [e.label for e in app.expander])
                turn = store.history.turns(app.session_state["chat"])[0]
                print("Live search mode:", turn["mode"])
                answer, sources = turn["answer"], turn["sources"]
            self.assertRegex(answer.lower(), "9|nine")
            self.assertEqual((sources[0]["filename"], sources[0]["page"]), ("Study.pdf", 3))
            self.assertEqual(ask(store, "What is the capital of France?"), (UNKNOWN, []))
