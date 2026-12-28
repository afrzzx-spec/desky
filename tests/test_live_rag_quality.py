"""Optional real-Qwen answer and citation checks over isolated evidence fixtures.

Run with RUN_LIVE=1 when local Ollama and qwen2.5:3b-instruct are available.
No production files or vector stores are opened or modified.
"""
import os
import unittest

from core.llm import check
from config.settings import AppError
from rag.pipeline import UNKNOWN, ask


REPORT = "CYBER REPORT 1135 AND 1151.pdf"
REGULATIONS = "B.Tech-CSE-R2021-Amended-upto-December-2023.pdf"
NMAP = {"text": "Nmap stands for Network Mapper. It discovers hosts, examines open ports, and identifies services.",
        "filename": REPORT, "page": 3, "document_id": "report", "chunk_id": "report:3:0"}
WIRESHARK = {"text": "Wireshark captures and examines packets visible to a selected interface. Encrypted payloads are usually not readable as plain text.",
             "filename": REPORT, "page": 6, "document_id": "report", "chunk_id": "report:6:0"}
PEO = {"text": "Programme educational objectives include applying engineering concepts, formulating ethical and sustainable solutions, adapting to technology, and professional development.",
       "filename": REGULATIONS, "page": 5, "document_id": "regulations", "chunk_id": "regulations:5:0"}
IRRELEVANT = {"text": "The campus library opens at nine in the morning.", "filename": "Library.pdf",
              "page": 2, "document_id": "library", "chunk_id": "library:2:0"}


class EvidenceFixture:
    def search(self, question, selected=None):
        query = question.casefold()
        if "programme" in query or "objectives" in query:
            return [PEO], None
        if "wifi" in query:
            return [WIRESHARK], None
        if "wireshark" in query and "nmap" in query:
            return [NMAP, WIRESHARK], None
        if "wireshark" in query or "encrypted" in query or "limitation" in query:
            return [WIRESHARK], None
        if "nmap" in query or "network mapper" in query:
            return [NMAP], None
        return [IRRELEVANT], None


class LiveRagQuality(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if os.getenv("RUN_LIVE") != "1":
            raise unittest.SkipTest("set RUN_LIVE=1 to run local Ollama answer checks")
        try:
            check()
        except AppError as exc:
            raise unittest.SkipTest(f"local Ollama model unavailable: {exc}") from exc
        cls.store = EvidenceFixture()

    def test_single_document_factual_answer_and_citation(self):
        answer, sources = ask(self.store, "What does Nmap stand for?")
        self.assertIn("network mapper", answer.casefold())
        self.assertEqual([(s["filename"], s["page"]) for s in sources], [(REPORT, 3)])

    def test_multi_page_answer_cites_both_supported_pages(self):
        answer, sources = ask(self.store, "How do Nmap and Wireshark differ?")
        text = answer.casefold()
        self.assertTrue("host" in text or "port" in text)
        self.assertTrue("packet" in text or "traffic" in text)
        self.assertEqual({s["page"] for s in sources}, {3, 6})

    def test_multi_document_answer_cites_each_pdf(self):
        answer, sources = ask(self.store,
            "What does Nmap stand for, and what are the programme educational objectives?")
        self.assertIn("network mapper", answer.casefold())
        self.assertTrue("objective" in answer.casefold() or "graduate" in answer.casefold())
        self.assertEqual({s["filename"] for s in sources}, {REPORT, REGULATIONS})
        self.assertEqual({(s["filename"], s["page"]) for s in sources},
                         {(REPORT, 3), (REGULATIONS, 5)})

    def test_partially_supported_answer_marks_the_missing_part(self):
        answer, sources = ask(self.store, "What does Nmap stand for, and what is its purchase price?")
        self.assertIn("network mapper", answer.casefold())
        self.assertTrue(any(word in answer.casefold() for word in ("not stated", "not provided", "does not", "insufficient")))
        self.assertEqual([(s["filename"], s["page"]) for s in sources], [(REPORT, 3)])

    def test_unanswerable_question_does_not_get_an_unrelated_citation(self):
        answer, sources = ask(self.store, "What is the purchase price of the campus library?")
        self.assertEqual(answer, UNKNOWN)
        self.assertEqual(sources, [])

    def test_follow_up_uses_prior_topic_and_correct_page(self):
        answer, sources = ask(self.store, "What is its key limitation?", previous="How does Wireshark analyze traffic?")
        self.assertTrue("encrypt" in answer.casefold() or "payload" in answer.casefold())
        self.assertEqual([(s["filename"], s["page"]) for s in sources], [(REPORT, 6)])


if __name__ == "__main__":
    unittest.main()
