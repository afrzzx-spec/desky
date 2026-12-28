import re

from config.settings import MIN_SCORE, TOP_K
from core.workspace import terms


def _query_variants(question):
    # A comma plus a coordinating conjunction commonly separates independent asks.
    # Keep ordinary comparisons such as "Nmap and Wireshark" as one query.
    clauses = re.split(r",\s*(?:and|also)\s+", question, flags=re.IGNORECASE)
    if len(clauses) < 2 or any(len(re.findall(r"[\w-]+", clause)) < 3 for clause in clauses):
        return [question]
    return list(dict.fromkeys([question, *(clause.strip() for clause in clauses)]))


def _near_duplicate(left, right):
    if left.get("document_id") != right.get("document_id") or left.get("page") != right.get("page"):
        return False
    a = re.findall(r"\w+", left.get("text", "").casefold())
    b = re.findall(r"\w+", right.get("text", "").casefold())
    if not a or not b:
        return False
    sa, sb = set(a), set(b)
    shared = len(sa & sb)
    return shared >= 8 and shared / min(len(sa), len(sb)) >= 0.84


def retrieve(store, question, selected=None, limit=TOP_K):
    if limit <= 0:
        return []
    scores, items = {}, {}
    clause_best = []
    variants = _query_variants(question)
    # Fuse lexical and semantic ranks per query. Independent clauses let a combined
    # question retrieve a source whose signal is otherwise diluted by another topic.
    for variant in variants:
        lexical, vectors = store.search(variant, selected)
        semantic = []
        similarity = {}
        if vectors:
            for text, meta, distance in zip(vectors["documents"][0],
                                            vectors["metadatas"][0], vectors["distances"][0]):
                score = 1 - distance
                if score >= MIN_SCORE:
                    semantic.append(dict(text=text, **meta))
                    similarity[meta["chunk_id"]] = score
        for ranking in (semantic, lexical):
            for rank, row in enumerate(ranking, 1):
                key = row["chunk_id"]
                items[key] = row
                scores[key] = scores.get(key, 0) + 1 / (10 + rank)
        if variant != variants[0]:
            semantic_best = max(semantic, key=lambda row: similarity[row["chunk_id"]], default=None)
            if semantic_best and similarity[semantic_best["chunk_id"]] >= 0.40:
                clause_best.append(semantic_best)
            else:
                lexical_best = lexical[0] if lexical else None
                if lexical_best:
                    overlap = set(terms(variant)) & set(terms(lexical_best.get("text", "")))
                    if len(overlap) >= 2:
                        clause_best.append(lexical_best)
    ranked = [items[k] for k in sorted(scores, key=scores.get, reverse=True)]
    unique = []
    # For an explicitly split independent question, reserve evidence for each
    # supported clause before filling the remaining context slots by global RRF.
    # This is clause coverage, not a document quota; multiple clauses may use one PDF.
    for row in [*clause_best, *ranked]:
        if any(_near_duplicate(row, prior) for prior in unique):
            continue
        unique.append(row)
        if len(unique) >= max(0, limit):
            break
    return unique
