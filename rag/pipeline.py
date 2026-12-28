import re

from config.settings import AppError
from core.retriever import retrieve
from core.llm import generate, SYSTEM
from core.workspace import terms

UNKNOWN = "The uploaded materials do not contain enough information to answer this question."


def evidence_prompt(matches, question):
    # Reserve output and template space. A UTF-8 byte is an upper bound on one BPE token.
    prompt = f"Question: {question}\nExcerpts:\n"
    room = 4096 - 512 - 160 - len(SYSTEM.encode()) - len(prompt.encode())
    evidence = {}
    words = set(terms(question))
    for i, item in enumerate(matches, 1):
        filename = item.get("filename", "document")
        page = item.get("page", "unknown")
        prefix = f"\n[{i}] Source: {filename}, page {page}. Excerpt: "
        budget = room // (len(matches) - i + 1) - len(prefix)
        if budget < 40:
            break
        text = item["text"]
        raw = text.encode()
        if len(raw) > budget:
            # Keep the window with the most query terms, even near the end of a long passage.
            spans = [m.start() for m in re.finditer(r"\w+", text) if m.group().casefold() in words]
            offsets = [len(text[:i].encode()) for i in spans[:256]]
            starts = [0] + [max(0, min(len(raw)-budget, p-budget//4)) for p in offsets]
            start = max(starts, key=lambda p: sum(p <= x < p+budget for x in offsets))
            raw = raw[start:start+budget]
        excerpt = raw.decode(errors="ignore")
        evidence[i] = dict(item, text=excerpt)
        prompt += prefix + excerpt
        room -= len(prefix) + len(raw)
    return prompt, evidence


def ask(store, question, selected=None, previous="", options=None):
    question = question.strip()
    if not question or len(question.encode()) > 768:
        raise AppError("Enter a short question (up to 768 UTF-8 bytes).")
    if previous and re.search(r"\b(it|its|they|their|them|that|those|these|this)\b|^and\b", question, re.I):
        question = f"{question}\nPrevious question for topic only: {previous.encode()[:200].decode(errors='ignore')}"
    matches = retrieve(store, question, selected)
    if not matches:
        return UNKNOWN, []
    prompt, evidence = evidence_prompt(matches, question)
    if not evidence:
        return UNKNOWN, []
    result = generate(prompt, **(options or {}))
    ids = result["sources"]
    answer = result["answer"].strip()
    if not answer or not ids or any(type(i) is not int or i not in evidence for i in ids):
        return UNKNOWN, []
    return answer, [evidence[i] for i in dict.fromkeys(ids)]
