import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from core.vector_store import Store
from core.workspace import Workspace
from core.retriever import retrieve
from rag.pipeline import ask, UNKNOWN
from test_pdf_processor import TestEncoder, pdf


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.store = Store(self.root)
        self.history = self.store.history
        self.enterContext(patch("core.vector_store.cached", return_value=False))
        self.store.index("Notes.pdf", pdf("Lab upstairs", "", "The library opens at nine."))
        self.one = self.store.documents()[0]["id"]
        self.store.index("Notes.pdf", pdf("Library closed on Monday."))
        self.two = next(d["id"] for d in self.store.documents() if d["id"] != self.one)

    def test_scope_and_restart(self):
        sources = retrieve(self.store, "library", [self.one])
        self.assertEqual([s["page"] for s in sources], [3])
        self.assertEqual(ask(self.store, "Monday", [self.one]), (UNKNOWN, []))
        chat = self.history.save(None, "When?", "Nine", sources, "Keyword")
        self.history.rename(chat, "Hours")
        self.history.configure(temperature=0.15)
        reopened = Workspace(self.root)
        self.assertEqual(reopened.chats()[0]["title"], "Hours")
        self.assertEqual(reopened.settings()["temperature"], 0.15)
        self.assertEqual(reopened.turns(chat)[0]["sources"], sources)
        self.store.delete(self.one)
        self.assertFalse((self.root/"uploads"/self.one).exists())
        self.assertNotIn("text", reopened.turns(chat)[0]["sources"][0])
        self.assertEqual([s["document_id"] for s in retrieve(self.store, "library")], [self.two])
        reopened.delete_chat(chat)
        self.assertEqual(self.history.turns(chat), [])

    @patch("core.vector_store.get_model", return_value=TestEncoder())
    def test_upgrade_and_removal(self, model):
        self.store.enable_semantic()
        self.assertEqual(self.store.db.count(), 3)
        self.assertTrue(all(d["semantic"] for d in self.store.documents()))
        self.store.delete(self.one)
        self.assertEqual(self.store.db.count(), 1)
        self.assertEqual(retrieve(self.store, "library")[0]["document_id"], self.two)

    @patch("core.vector_store.get_model", return_value=TestEncoder())
    def test_failed_upgrade(self, model):
        with patch("core.vector_store.encode", side_effect=RuntimeError("interrupted")):
            with self.assertRaises(RuntimeError):
                self.store.enable_semantic()
        self.assertEqual(len(retrieve(self.store, "library")), 2)
        self.assertEqual(self.store.db.count(), 0)

    @patch("core.llm.check")
    def test_navigation(self, check):
        import streamlit as st
        st.cache_resource.clear()
        self.addCleanup(st.cache_resource.clear)
        self.enterContext(patch("core.vector_store.Store", return_value=self.store))
        script = str(Path(__file__).resolve().parents[1] / "app.py")
        app = AppTest.from_file(script, default_timeout=30).run()

        def click(key):
            app.button(key=key).click().run()
            self.assertFalse(app.exception or app.error)

        next(b for b in app.button if b.label.startswith("Library")).click().run()
        click("ask"+self.one)
        self.assertEqual(app.multiselect[0].value, [self.one])
        app.chat_input[0].set_value("Monday").run()
        self.assertEqual(self.history.turns(app.session_state["chat"])[0]["answer"], UNKNOWN)
        self.assertEqual(app.multiselect[0].value, [self.one])
        next(b for b in app.button if b.label == "Model settings").click().run()
        chat = app.session_state["chat"]
        self.assertEqual(self.history.scope(chat), [self.one])
        app.slider[0].set_value(0.4)
        next(b for b in app.button if b.label == "Save settings").click().run()
        self.assertEqual(self.history.settings()["temperature"], 0.4)
        click("recent"+chat)
        self.assertEqual(app.multiselect[0].value, [self.one])
        next(b for b in app.button if b.label.startswith("Library")).click().run()
        app.checkbox(key="sure"+self.one).check().run()
        click("remove"+self.one)
        self.assertEqual(len(self.store.documents()), 1)
        app.session_state["go"] = "History"
        app.run()
        app.text_input(key="title"+chat).set_value("Library study")
        click("rename"+chat)
        self.assertEqual(self.history.chats()[0]["title"], "Library study")
        app.checkbox(key="clear"+chat).check().run()
        click("delete"+chat)
        self.assertEqual(self.history.chats(), [])
