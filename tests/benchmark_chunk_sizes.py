"""Read-only local MiniLM chunk-size comparison on known pages in the sample corpus."""
from pathlib import Path
import sys
from time import perf_counter

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from config.settings import DATA
from core.embeddings import encode, get_model
from core.pdf_processor import pages
from core.text_chunker import chunks


def main():
    pdfs = list((DATA / "uploads").glob("*/CYBER REPORT 1135 AND 1151.pdf"))
    if not pdfs:
        raise SystemExit("The read-only benchmark PDF is unavailable.")
    source = pdfs[0]
    raw = source.read_bytes()
    model = get_model()
    eval_questions = [
        ("What is Nmap used for?", 3),
        ("What does Wireshark capture?", 4),
        ("What does Nmap stand for?", 3),
        ("What is the purpose of the loopback demonstration?", 2),
    ]
    query_vectors = np.asarray(encode(model, [q for q, _ in eval_questions]))
    print("PDF:", source.name, "questions:", len(eval_questions))
    for size, overlap in ((300, 50), (500, 75), (700, 100)):
        documents = []
        started = perf_counter()
        for page in pages(source.name, raw):
            documents.extend(chunks(page, "benchmark", model, size=size, overlap=overlap))
        build_seconds = perf_counter() - started
        texts = [text for text, _ in documents]
        metadata = [meta for _, meta in documents]
        vectors = np.asarray(encode(model, texts))
        scores = query_vectors @ vectors.T
        hits = []
        for (_, expected_page), row in zip(eval_questions, scores):
            order = np.argsort(row)[::-1][:4]
            hits.append(any(metadata[int(i)]["page"] == expected_page for i in order))
        effective = min(size, model.max_seq_length - model.tokenizer.num_special_tokens_to_add(pair=False))
        print(f"requested={size}/{overlap} effective_tokens={effective}/{overlap} "
              f"count={len(documents)} build={build_seconds:.3f}s "
              f"page-hit@4={sum(hits)}/{len(hits)}")


if __name__ == "__main__":
    main()
