# desky. architecture

## Application shell

The React/Vite frontend contains Dashboard, Chat, Library, History, and Settings pages under `frontend/src/pages`. `frontend/src/main.tsx` owns the persistent shell, navigation, shared API state, and global GhostFibers background. `frontend/src/services/api.ts` calls same-origin `/api` routes. In development, Vite proxies `/api` to Uvicorn; in production, FastAPI serves `frontend/dist`.

`backend/main.py` registers the local HTTP handlers with FastAPI when installed and retains a Starlette fallback. Uvicorn runs one worker and creates one `Store` in application lifespan. The original Streamlit app remains in `app.py` and uses the same `data/` library. Do not run multiple server processes against one data directory.

## HTTP API

| Route | Purpose |
| --- | --- |
| `GET /api/health`, `GET /api/overview` | Runtime status, library summary, conversations, and counts |
| `GET /api/documents` | Indexed manifests and PDF metadata |
| `POST /api/documents/upload` | Upload and index one PDF, up to 50 MiB |
| `GET /api/documents/{doc}`, `DELETE /api/documents/{doc}` | Read or remove a known document |
| `GET /api/documents/{doc}/file` | Serve the stored PDF for the frontend citation link |
| `POST /api/chat` | Retrieve evidence, generate, validate citations, and save a turn |
| `GET /api/conversations`, `GET/PATCH/DELETE /api/conversations/{key}` | Conversation list, detail, rename, and deletion |
| `GET/PATCH /api/settings` | Read and validate generation preferences |
| `GET /api/ai/status`, `POST /api/ai/semantic` | Check local AI/vector status or explicitly enable semantic indexing |

Success responses use a `data` object; errors use an `error` object. PDF requests return the PDF bytes. The app restricts hosts and browser origins to local addresses and sets response security headers.

## Ingestion and storage

1. Upload validation checks PDF signature, filename, size, and password protection. PyMuPDF extracts nonblank physical pages and keeps their original 1-based page numbers.
2. Chunking is page-aware. With MiniLM, requested 300-token chunks are capped to the encoder sequence limit minus special tokens (254 content tokens in the tested environment), with default 50-token overlap. Keyword-only fallback indexing uses word windows.
3. SQLite FTS5 stores passage text and page/document identifiers. When semantic indexing is enabled, normalized MiniLM embeddings are generated on CPU in batches of 16 and stored in the persistent ChromaDB cosine collection `college_minilm_v1`.
4. Content SHA-256 identifies duplicate PDFs. A per-document manifest and `.pending`/`.deleting` markers support interrupted index and deletion recovery. The library stores PDFs under `data/uploads/`.
5. `data/study.sqlite3` holds FTS passages, preferences, conversations, turns, scopes, and saved citation snapshots. `data/chroma_db/` holds vectors. These are local user data and are excluded from Git.

## Retrieval and generation

Search runs SQLite FTS5 keyword retrieval and, for semantically indexed documents, MiniLM query encoding followed by ChromaDB cosine search. Semantic candidates below `MIN_SIMILARITY` (default 0.30) are removed. The default candidate count is 12. Reciprocal rank fusion uses `1 / (10 + rank)` for the lexical and semantic lists, merges duplicate chunk IDs, and caps context at four results.

Independent clauses preceded by comma plus “and” or “also” are searched in addition to the original question. A semantic clause anchor is included when similarity is at least 0.40; lexical evidence can anchor a clause when at least two query terms match. Remaining slots are filled from the fused ranking. Ordinary comparisons are kept intact as one query.

For pronoun-based follow-ups, the preceding question may be appended for topic context; prior answers are not evidence. `rag/pipeline.py` allocates a conservative UTF-8 byte budget within a 4096-token context, includes source filename and page labels, and trims excerpts around query terms. Ollama receives a structured JSON request. The backend accepts only integer excerpt IDs present in that context and constructs citation details from the matching evidence records, rather than trusting model-supplied filenames or page numbers.

This validation guarantees that accepted source IDs map to supplied evidence. It cannot guarantee that the model’s wording is factually supported by those excerpts.

## Local model client

`core/llm.py` connects to `http://127.0.0.1:{LOCAL_OLLAMA_PORT}/api`, default port 11434. It disables proxy inheritance, checks for `qwen2.5:3b-instruct`, serializes generation, requests a 4096-token context, and reports connection/timeouts as local application errors. Ollama controls whether the model uses CPU or GPU. The embedding model is configured for CPU.

## Test boundaries

The default Python suite uses disposable stores and does not require Ollama. `tests/test_live_rag_quality.py` is opt-in via `RUN_LIVE=1`; its evidence fixtures are in memory and it invokes the actual configured local Qwen model. Retrieval metrics are reported separately by `tests/evaluate_rag.py`, using the local indexed PDFs in read-only evaluation runs. The retrieval dataset is small and does not represent general answer accuracy.
