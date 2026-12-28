import unittest
from unittest.mock import patch

from rag.pipeline import evidence_prompt, ask
from core.llm import SYSTEM
from core.retriever import _near_duplicate, _query_variants, retrieve


class RagPipelineTests(unittest.TestCase):
    def test_only_independent_comma_and_clauses_are_split(self):
        compound = "What does Nmap stand for, and what are the programme objectives?"
        self.assertEqual(len(_query_variants(compound)), 3)
        comparison = "How do Nmap and Wireshark differ?"
        self.assertEqual(_query_variants(comparison), [comparison])

    def test_independent_query_clauses_retrieve_both_documents(self):
        first = {"text": "Nmap stands for Network Mapper.", "filename": "Network.pdf",
                 "page": 3, "document_id": "a", "chunk_id": "a3"}
        second = {"text": "Programme educational objectives describe graduate outcomes.",
                  "filename": "Regulations.pdf", "page": 5, "document_id": "b", "chunk_id": "b5"}

        class FakeStore:
            def __init__(self):
                self.queries = []

            def search(self, question, selected):
                self.queries.append(question)
                row = second if "programme" in question.casefold() else first
                return [row], None

        store = FakeStore()
        result = retrieve(store,
            "What does Nmap stand for, and what are the programme educational objectives?", limit=4)
        self.assertEqual({row["document_id"] for row in result}, {"a", "b"})
        self.assertEqual(len(store.queries), 3)

    def test_distinct_same_page_evidence_is_not_removed_as_duplicate(self):
        first = {"text": "Initial objectives define graduate education and preparation.",
                 "document_id": "a", "page": 5}
        unique = {"text": "Assessment criteria list required credits and course completion rules.",
                  "document_id": "a", "page": 5}
        self.assertFalse(_near_duplicate(first, unique))

    def test_hybrid_retrieval_fuses_ranks_and_respects_limit(self):
        first = {"text": "A sufficiently distinct first passage about network scanning.",
                 "filename": "A.pdf", "page": 1, "document_id": "a", "chunk_id": "a1"}
        second = {"text": "A sufficiently distinct second passage about packet capture.",
                  "filename": "A.pdf", "page": 2, "document_id": "a", "chunk_id": "a2"}
        third = {"text": "A sufficiently distinct third passage about routing tables.",
                 "filename": "B.pdf", "page": 3, "document_id": "b", "chunk_id": "b1"}

        class FakeStore:
            def search(self, question, selected):
                metadata = lambda row: {key: value for key, value in row.items() if key != "text"}
                return [first, second], {
                    "documents": [[first["text"], third["text"]]],
                    "metadatas": [[metadata(first), metadata(third)]],
                    "distances": [[0.1, 0.2]],
                }

        result = retrieve(FakeStore(), "network scanning", limit=2)
        self.assertEqual([row["chunk_id"] for row in result], ["a1", "b1"])

    def test_overlapping_chunks_are_deduplicated_only_within_same_page(self):
        original = {"text": "the library opens at nine in the morning for students",
                    "document_id": "a", "page": 4}
        overlap = {"text": "the library opens at nine in the morning for students and staff",
                   "document_id": "a", "page": 4}
        other_page = dict(overlap, page=5)
        other_document = dict(overlap, document_id="b")
        self.assertTrue(_near_duplicate(original, overlap))
        self.assertFalse(_near_duplicate(original, other_page))
        self.assertFalse(_near_duplicate(original, other_document))

    def test_context_keeps_source_labels_and_excerpt_ids(self):
        matches = [
            {"text": "The library opens at nine in the morning.", "filename": "Course A.pdf",
             "page": 4, "document_id": "a" * 64, "chunk_id": "a:4:0"},
            {"text": "Wireshark examines captured network packets.", "filename": "Course B.pdf",
             "page": 9, "document_id": "b" * 64, "chunk_id": "b:9:0"},
        ]
        prompt, evidence = evidence_prompt(matches, "What time does the library open?")
        self.assertIn("[1] Source: Course A.pdf, page 4", prompt)
        self.assertIn("[2] Source: Course B.pdf, page 9", prompt)
        self.assertEqual(set(evidence), {1, 2})
        self.assertEqual(evidence[1]["page"], 4)
        self.assertEqual(evidence[2]["document_id"], "b" * 64)

    def test_context_stays_within_reserved_byte_budget(self):
        rows = [{"text": ("network evidence " * 1000), "filename": f"Doc{i}.pdf", "page": i,
                 "document_id": str(i), "chunk_id": f"{i}:1"} for i in range(4)]
        prompt, evidence = evidence_prompt(rows, "Summarize network evidence")
        self.assertTrue(evidence)
        self.assertLessEqual(len(prompt.encode()) + len(SYSTEM.encode()) + 512 + 160, 4096)

    @patch("rag.pipeline.generate", return_value={"answer": "Nine.", "sources": [1, 2]})
    @patch("rag.pipeline.retrieve")
    def test_multidocument_citations_are_validated_and_preserved(self, retrieve, generate):
        rows = [
            {"text": "The library opens at nine.", "filename": "A.pdf", "page": 2,
             "document_id": "a" * 64, "chunk_id": "a:2:0"},
            {"text": "The north entrance opens at nine.", "filename": "B.pdf", "page": 7,
             "document_id": "b" * 64, "chunk_id": "b:7:0"},
        ]
        retrieve.return_value = rows
        answer, sources = ask(object(), "When does it open?")
        self.assertEqual(answer, "Nine.")
        self.assertEqual([(s["filename"], s["page"]) for s in sources], [("A.pdf", 2), ("B.pdf", 7)])
        generate.assert_called_once()

    @patch("rag.pipeline.generate", return_value={"answer": "Unsupported.", "sources": [3]})
    @patch("rag.pipeline.retrieve")
    def test_unretrieved_citation_id_is_rejected(self, retrieve, generate):
        retrieve.return_value = [{"text": "Only this is supported.", "filename": "A.pdf", "page": 1,
                                  "document_id": "a" * 64, "chunk_id": "a:1:0"}]
        self.assertEqual(ask(object(), "What is supported?"),
                         ("The uploaded materials do not contain enough information to answer this question.", []))

    @patch("rag.pipeline.generate", return_value={"answer": "supported", "sources": [1, 2]})
    @patch("rag.pipeline.retrieve")
    def test_adjacent_evidence_can_support_a_boundary_answer(self, retrieve, generate):
        retrieve.return_value = [
            {"text": "The procedure begins with approval.", "filename": "Guide.pdf", "page": 3,
             "document_id": "a" * 64, "chunk_id": "a:3:0"},
            {"text": "The final step is to record the result.", "filename": "Guide.pdf", "page": 3,
             "document_id": "a" * 64, "chunk_id": "a:3:250"},
        ]
        answer, sources = ask(object(), "What are the first and last steps?")
        self.assertEqual(answer, "supported")
        self.assertEqual([source["chunk_id"] for source in sources], ["a:3:0", "a:3:250"])


if __name__ == "__main__":
    unittest.main()
