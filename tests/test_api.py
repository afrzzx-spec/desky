import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from starlette.testclient import TestClient
from backend.main import create_app, markdown
from core.vector_store import Store
from test_pdf_processor import pdf


class LocalAPI(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory(ignore_cleanup_errors=True))
        self.store = Store(Path(tmp))
        self.client = self.enterContext(TestClient(create_app(self.store), base_url="http://localhost"))

    def upload(self, name, data):
        return self.client.post("/api/documents/upload", files={"file": (name, data, "application/pdf")})

    def test_library_chat(self):
        c = self.client
        self.assertTrue(c.get("/api/health").json()["data"]["ready"])
        data = pdf("Laboratory", "", "The university library opens at 9 am.")
        self.assertEqual(self.upload("Course.pdf", data).status_code, 201)
        self.assertFalse(self.upload("copy.pdf", data).json()["data"]["added"])
        doc = c.get("/api/documents").json()["data"][0]
        url = "/api/documents/" + doc["id"]
        self.assertEqual(c.get(url).json()["data"]["pages"], 3)
        self.assertEqual(c.get(url + "/file").content, data)
        self.assertEqual(c.patch("/api/settings", json={"temperature": 0.15}).status_code, 200)
        self.assertEqual(c.get("/api/settings").json()["data"]["temperature"], 0.15)
        result = c.post("/api/chat", json={"question": "galactic planets", "selected": [doc["id"]]}).json()["data"]
        self.assertFalse(result["turn"]["sources"])
        chat = "/api/conversations/" + result["id"]
        self.assertEqual(c.patch(chat, json={"title": "Hours"}).json()["data"]["title"], "Hours")
        self.assertEqual(c.get(chat).json()["data"]["selected"], [doc["id"]])
        self.assertEqual(c.get("/api/overview").json()["data"]["stats"],
                         dict(pdfs=1, indexed=1, bytes=len(data), pages=3, questions=1))
        self.assertEqual(c.delete(url).status_code, 200)
        self.assertEqual(c.get(url + "/file").status_code, 404)
        self.assertEqual(c.delete(chat).status_code, 200)
        self.assertEqual(c.get("/api/overview").json()["data"]["stats"]["questions"], 0)

    def test_validation(self):
        self.assertEqual(self.upload("../outside.pdf", pdf("Hi")).status_code, 400)
        self.assertEqual(self.upload("bad.pdf", b"stuff").status_code, 400)
        self.assertEqual(self.client.patch("/api/settings", json={"model": "invalid"}).status_code, 422)
        self.assertEqual(self.client.get("/api/documents", headers={"Origin":"https://example.org"}).status_code, 403)
        self.assertNotIn("<img", markdown.render('<img src="x"> ![alt](https://example.org)'))
        self.assertIn("<pre>", markdown.render("~~~js\nlet x=1\n~~~"))

    @unittest.skipUnless(os.getenv("RUN_LIVE") == "1", "requires local Qwen")
    def test_live_api(self):
        self.assertIsNone(self.client.get("/api/ai/status").json()["data"]["error"])
        self.upload("Study.pdf", pdf("Intro", "", "The library opens at 9 am."))
        result = self.client.post("/api/chat", json={"question":"What time does the library open?"})
        self.assertEqual(result.status_code, 200, result.text)
        turn = result.json()["data"]["turn"]
        self.assertRegex(turn["answer"].lower(), "9|nine")
        self.assertEqual(turn["sources"][0]["page"], 3)
        self.assertEqual(turn["sources"][0]["filename"], "Study.pdf")
