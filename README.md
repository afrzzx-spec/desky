# desky.

**desky.** is a local-first PDF study assistant. It indexes selectable PDF text, retrieves relevant passages with local semantic and keyword search, asks a locally hosted Qwen model to answer, and returns citations linked to the original PDF page.

## Features

- Five-page React workspace: Dashboard, Chat, Library, History, and Settings.
- PDF upload, page-aware indexing, library management, and saved conversations.
- Hybrid retrieval with MiniLM embeddings in ChromaDB, SQLite FTS5, and reciprocal rank fusion.
- Clause fan-out for independent questions written as comma-separated “and” or “also” clauses.
- Local Qwen generation through Ollama, with server-validated excerpt IDs and PDF page citations.
- Existing Streamlit interface remains available as a local fallback.

## Architecture

```mermaid
flowchart LR
  PDF[PDF upload] --> EXT[PyMuPDF page extraction]
  EXT --> CH[Page-aware chunks]
  CH --> FTS[SQLite FTS5]
  CH --> EMB[MiniLM on CPU]
  EMB --> VDB[ChromaDB cosine search]
  FTS --> RRF[Hybrid retrieval and RRF]
  VDB --> RRF
  RRF --> CTX[Bounded evidence with source labels]
  CTX --> Q[Local Qwen through Ollama]
  Q --> VAL[Validate excerpt IDs]
  VAL --> UI[Answer and PDF page citations]
```

The FastAPI application and the original Streamlit fallback reuse the same local storage and RAG modules. Run only one server against a given data folder at a time. The React client talks to the local `/api` routes; the built frontend is served by FastAPI, and Vite proxies those routes in development.

### Retrieval and citations

PyMuPDF extracts nonblank pages while retaining physical page numbers. MiniLM chunks are capped by the encoder’s sequence limit (254 content tokens in the tested environment), with a default overlap of 50 tokens. SQLite FTS5 provides stemming and BM25 keyword matches. ChromaDB uses cosine distance. The retriever fuses up to 12 candidates from each search path and returns up to four excerpts by default.

When a question contains independent clauses separated by “, and …” or “, also …”, desky. searches the full question and its clauses. A high-confidence semantic result can anchor each clause before the remaining context is filled by RRF. Ordinary comparisons such as “How do Nmap and Wireshark differ?” remain a single query. The evidence prompt includes the filename and page. Ollama returns excerpt IDs; the backend maps valid IDs back to stored filename, page, and text. Invalid or missing IDs are not accepted as citations.

### Local services

- **Ollama:** `qwen2.5:3b-instruct`, requested with a 4096-token context. The model must be installed separately.
- **Embeddings:** `sentence-transformers/all-MiniLM-L6-v2`, explicitly configured to run on CPU.
- **Vector search:** ChromaDB persistent cosine collection.
- **Keyword search and user data:** SQLite FTS5, conversations, settings, and citation snapshots.

The app does not send PDFs or prompts to a hosted AI API. Installing the Python packages and downloading Ollama/MiniLM model files requires network access; runtime document search and generation are local.

## Requirements

- Windows 11 (the included launcher is PowerShell), Python 3.12, Node.js 20.19+ or 22.12+, and npm.
- Ollama installed separately with `qwen2.5:3b-instruct` available for answer generation.
- About 4 GB of VRAM is the target for the 3B model, but actual Ollama placement depends on the installed Ollama build and hardware. MiniLM embeddings use CPU in this project.

## Windows setup

From the project root in PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
npm.cmd --prefix frontend ci
.\.venv\Scripts\python.exe -m pip check
```

Install and start Ollama separately. If the Ollama desktop app is not already running, open a separate PowerShell window and run:

```powershell
ollama serve
```

Check whether the model is already installed:

```powershell
ollama list
```

If it is missing, install it deliberately with `ollama pull qwen2.5:3b-instruct`. This downloads model files; it is not part of Python or npm setup.

Copy `.env.example` to `.env` only if you need to change local settings. The defaults work without a `.env` file.

Launch the production build:

```powershell
.\Start-StudyDesk.ps1
```

Open `http://127.0.0.1:8000`. The launcher builds `frontend/dist` if needed. Press Ctrl+C to stop it. Use one application server per `data/` directory.

For development, run `Start-StudyDesk.ps1 -Dev`; the API runs on port 8000 and Vite on port 5173. `Start-StudyDesk.ps1 -Check` smoke-tests the built app and API. `Start-StudyDesk.ps1 -Setup` installs the launcher’s backend/frontend dependencies and checks TypeScript; it does not install Ollama or its models.

### Streamlit fallback

Stop the React/Uvicorn server first, then run:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Open `http://127.0.0.1:8501`. Both interfaces use the same local storage; do not run them simultaneously against `data/`.

## Configuration

| Variable | Default | Description |
| --- | --- | --- |
| `LOCAL_OLLAMA_PORT` | `11434` | Local Ollama API port; the client connects to `127.0.0.1`. |
| `MINILM_PATH` | Hugging Face model ID | Optional path to a complete local MiniLM snapshot. |
| `CHUNK_SIZE` | `300` | Requested embedding chunk size, capped by MiniLM’s tokenizer limit. |
| `CHUNK_OVERLAP` | `50` | Chunk overlap in tokenizer units. |
| `MIN_SIMILARITY` | `0.30` | Minimum cosine similarity for semantic candidates. |
| `RAG_CANDIDATES` | `12` | Maximum semantic candidates requested, bounded below by the final top-k. |

Temperature, top-p, and output length are changed in Settings and saved in the local SQLite database.

## Tests and checks

```powershell
.\.venv\Scripts\python.exe -m compileall -q backend core rag config tests
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m unittest discover -s tests -p 'test_*.py' -v
npm.cmd --prefix frontend run typecheck
npm.cmd --prefix frontend run build
node tests/web_check.mjs
```

Normal tests use temporary stores and do not require Ollama. The optional real-Qwen answer checks use isolated evidence fixtures and require a running local model:

```powershell
$env:RUN_LIVE = '1'
.\.venv\Scripts\python.exe -m unittest discover -s tests -p 'test_live_rag_quality.py' -v
Remove-Item Env:RUN_LIVE
```

`tests/evaluate_rag.py` compares retrieval against a small set of manually checked pages in the local library without intentionally changing its contents. `tests/benchmark_chunk_sizes.py` measures chunk behavior against a sample PDF in the library. `tests/web_check.mjs` launches an isolated temporary API library and headless Edge browser; it requires Microsoft Edge at the path set in that script. These are small project-specific checks, not general accuracy claims.

## Project layout

```text
backend/       FastAPI app, request validation, and local API routes
components/    Existing Streamlit UI components
config/        Runtime paths, model, and retrieval settings
core/          PDF processing, embeddings, vector store, SQLite, and Ollama client
frontend/      React, TypeScript, Vite app and pages
rag/           Retrieval context construction and answer validation
tests/         Unit, API, browser, retrieval evaluation, and optional live checks
data/          Local PDFs, ChromaDB, SQLite, and user-generated state (ignored by Git)
```

## Privacy, security, and limitations

`data/`, PDF files, SQLite databases, ChromaDB, local environments, and `.env` files are excluded from Git. The local database is not encrypted. The backend listens on loopback and accepts the configured local origins. Back up `data/` only while the application is stopped, and keep those backups private.

Scanned PDFs without selectable text are not OCR-processed. PyMuPDF may extract tables, columns, and equations imperfectly. A citation identifies the excerpt supplied to the model; it does not prove every generated statement is correct. Ollama must be running for answer generation. The current chat waits for a complete response and does not stream tokens or cancel generation.

### Troubleshooting

- If Ollama is unavailable, check `ollama list` and start its service with `ollama serve`. Install the Qwen model only if it is missing.
- If a page cannot be found, confirm that its text is selectable, check the selected PDFs, and try distinctive words from the page.
- If the frontend is stale, stop the server, run `npm.cmd --prefix frontend run build`, and restart `Start-StudyDesk.ps1`.
- If a port is occupied, stop the existing application process before starting another one against the same local data.

## Possible future work

Optional local OCR and a broader manually labeled answer-quality evaluation are not implemented. The current retrieval evaluation is small, and a local Ollama generation run is required to assess live answer quality.

## License

No license is currently declared. Add a license file before granting others permission to reuse or redistribute this project.
