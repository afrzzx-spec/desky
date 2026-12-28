"""Read-only retrieval evaluation against explicitly inspected local PDF pages."""
import sys
from pathlib import Path
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.retriever import retrieve
from core.vector_store import Store
from core.retriever import _near_duplicate
from config.settings import MIN_SCORE
from core.embeddings import get_model


REPORT = "CYBER REPORT 1135 AND 1151.pdf"
REGULATIONS = "B.Tech-CSE-R2021-Amended-upto-December-2023.pdf"
CASES = [
    ("What is Nmap used for?", {(REPORT, 3)}),
    ("What does Wireshark capture?", {(REPORT, 3), (REPORT, 4)}),
    ("What does Nmap stand for?", {(REPORT, 3)}),
    ("What is the purpose of the loopback demonstration?", {(REPORT, 2), (REPORT, 3)}),
    ("What is the main lesson about using security tools?", {(REPORT, 2)}),
    ("How do Nmap and Wireshark differ?", {(REPORT, 6)}),
    ("What are the programme educational objectives?", {(REGULATIONS, 5)}),
    ("What does Nmap stand for, and what are the programme educational objectives?",
     {(REPORT, 3), (REGULATIONS, 5)}),
]


def baseline_retrieve(store, question, limit):
    """Previous single-query RRF, retained here to compare the clause fan-out."""
    lexical, vectors = store.search(question)
    semantic = []
    if vectors:
        semantic = [dict(text=text, **meta)
                    for text, meta, distance in zip(vectors["documents"][0],
                                                    vectors["metadatas"][0], vectors["distances"][0])
                    if 1 - distance >= MIN_SCORE]
    scores, items = {}, {}
    for ranking in (semantic, lexical):
        for rank, row in enumerate(ranking, 1):
            key = row["chunk_id"]
            items[key] = row
            scores[key] = scores.get(key, 0) + 1 / (10 + rank)
    ranked = [items[key] for key in sorted(scores, key=scores.get, reverse=True)]
    unique = []
    for row in ranked:
        if any(_near_duplicate(row, prior) for prior in unique):
            continue
        unique.append(row)
        if len(unique) >= limit:
            break
    return unique


def report(label, records):
    ranks, times = [], []
    for question, expected, ranked, elapsed in records:
        rank = next((i for i, item in enumerate(ranked, 1) if item in expected), None)
        ranks.append(1 / rank if rank else 0)
        times.append(elapsed)
    print(f"\n{label}: MRR@8={sum(ranks)/len(ranks):.3f} "
          f"mean_ms={sum(times)/len(times):.1f}")
    for k in (1, 3, 4, 8):
        page = [len(expected & set(ranked[:k])) / len(expected)
                for _, expected, ranked, _ in records]
        docs = [len({name for name, _ in expected} & {name for name, _ in ranked[:k]})
                / len({name for name, _ in expected}) for _, expected, ranked, _ in records]
        print(f"  page_recall@{k}={sum(page)/len(page):.3f} "
              f"document_recall@{k}={sum(docs)/len(docs):.3f}")


def main():
    store = Store()
    get_model()  # exclude the one-time MiniLM load from both timing baselines
    available = {doc["name"] for doc in store.documents()}
    active = [(question, expected) for question, expected in CASES
              if {name for name, _ in expected} <= available]
    if not active:
        raise SystemExit("Required locally indexed evaluation PDFs are unavailable.")
    baseline, current = [], []
    for question, expected in active:
        started = perf_counter()
        old_rows = baseline_retrieve(store, question, 8)
        old_elapsed = (perf_counter() - started) * 1000
        baseline.append((question, expected,
                         [(row["filename"], row["page"]) for row in old_rows], old_elapsed))
        started = perf_counter()
        new_rows = retrieve(store, question, limit=8)
        elapsed = (perf_counter() - started) * 1000
        current.append((question, expected,
                        [(row["filename"], row["page"]) for row in new_rows], elapsed))
    print("RAG retrieval comparison (local indexed PDFs; no data writes)")
    report("Previous single-query RRF", baseline)
    report("Clause fan-out + RRF", current)
    single_pdf = [i for i in range(len(active))
                  if len({name for name, _ in active[i][1]}) == 1]
    report("Previous single-document subset", [baseline[i] for i in single_pdf])
    report("Current single-document subset", [current[i] for i in single_pdf])
    for old, new in zip(baseline, current):
        if len({name for name, _ in old[1]}) > 1:
            print(f"Multi-document: {old[0]}\n  before@4={old[2][:4]}\n  after @4={new[2][:4]}")


if __name__ == "__main__":
    main()
