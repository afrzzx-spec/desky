"""Loopback-only HTTP interface for desky. local services."""
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Literal

import pymupdf
from markdown_it import MarkdownIt
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException
from starlette.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse
from starlette.routing import Route
from starlette.staticfiles import StaticFiles

from config.settings import MODEL, ROOT, AppError
from core import llm
from core.embeddings import cached
from core.vector_store import Store
from rag.pipeline import ask

try:
    from fastapi import FastAPI
except ModuleNotFoundError as exc:
    if exc.name != "fastapi":
        raise
    from starlette.applications import Starlette
    FastAPI = None

log = logging.getLogger("uvicorn.error")
DIST = ROOT / "frontend" / "dist"
ORIGINS = [f"http://{host}:{port}" for host in ("localhost", "127.0.0.1") for port in (5173, 8000)]
LIMIT = 50 * 1024 * 1024
markdown = MarkdownIt("commonmark", {"html": False}).disable(["image", "link", "autolink"])


class Payload(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Preferences(Payload):
    temperature: float = Field(default=0.2, ge=0, le=0.8)
    top_p: float = Field(default=0.9, ge=0.1, le=1)
    num_predict: Literal[256, 384, 512] = 512


class Question(Payload):
    question: str = Field(min_length=1, max_length=768)
    conversation: str | None = Field(default=None, pattern="^[a-f0-9]{32}$")
    selected: list[str] = Field(default_factory=list, max_length=500)


class Title(Payload):
    title: str = Field(min_length=1, max_length=80)


def ok(data, status=200):
    return JSONResponse({"data": data}, status_code=status)


def fail(message, status):
    return JSONResponse({"error": message}, status_code=status)


async def parse(request, model):
    try:
        return model.model_validate_json(await request.body())
    except ValidationError as exc:
        raise HTTPException(422, exc.errors()[0]["msg"]) from exc


@lru_cache(maxsize=2048)
def page_count(path, modified):
    with pymupdf.open(path) as pdf:
        return pdf.page_count


def metadata(store):
    with store.lock:
        docs = store.documents()
        for d in docs:
            path = store._file(d)
            try:
                stat = path.stat()
                d.update(pages=page_count(path, stat.st_mtime_ns),
                         uploaded=datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat(),
                         status="Indexed")
            except (OSError, RuntimeError, ValueError):
                d.update(pages=None, uploaded=None, status="Unavailable")
        return docs


def find(rows, key):
    for row in rows:
        if row["id"] == key:
            return row
    raise HTTPException(404, "This item no longer exists.")


def formatted(turn):
    return dict(turn, html=markdown.render(turn["answer"]))


def submit(store, payload):
    history = store.history
    with store.lock:
        docs = {d["id"]: d for d in store.documents()}
        selected = payload.selected or list(docs)
        if not set(selected).issubset(docs):
            raise AppError("A selected PDF is missing. Update your selection.")
        if not selected:
            raise AppError("Upload a PDF before asking a question.")
        modes = {docs[key]["semantic"] for key in selected}
        mode = "Mixed" if len(modes) > 1 else "Hybrid" if True in modes else "Keyword"
        previous = ""
        if payload.conversation:
            find(history.chats(), payload.conversation)
            turns = history.turns(payload.conversation)
            if turns:
                previous = turns[-1]["question"]
    answer, sources = ask(store, payload.question, selected, previous, history.settings())
    with store.lock:
        if not set(selected).issubset({d["id"] for d in store.documents()}):
            raise AppError("The library changed. Please ask again.")
        key = history.save(payload.conversation, payload.question, answer, sources, mode, payload.selected)
        return ok({"id": key, "turn": formatted(history.turns(key)[-1])})


def create_app(existing=None):
    @asynccontextmanager
    async def lifespan(server):
        server.state.store = existing if existing is not None else await run_in_threadpool(Store)
        if FastAPI is None:
            log.warning("FastAPI unavailable. Serving the same local routes using Starlette.")
        yield

    if FastAPI:
        app = FastAPI(title="desky.", lifespan=lifespan)
    else:
        app = Starlette(lifespan=lifespan)

    def endpoint(path, *methods):
        def register(fn):
            if FastAPI:
                app.add_api_route(path, fn, methods=list(methods))
            else:
                app.router.routes.append(Route(path, fn, methods=list(methods)))
            return fn
        return register

    async def local_only(request: Request, call_next):
        same_origin = "http://" + request.headers.get("host", "")
        if request.headers.get("origin") not in [None, same_origin, *ORIGINS]:
            return fail("Local requests only.", 403)
        # Browser navigations to local documentation are safe GETs and commonly
        # arrive without Origin while carrying Sec-Fetch-Site: cross-site.
        # Apply this defense to state-changing requests only.
        if (request.method in ("POST", "PATCH", "DELETE")
                and request.headers.get("sec-fetch-site") == "cross-site"
                and not request.headers.get("origin")):
            return fail("Cross-site request blocked.", 403)
        if request.method in ("POST", "PATCH", "DELETE"):
            limit = LIMIT + 65536 if request.url.path.endswith("/upload") else 65536
            size = request.headers.get("content-length", "0")
            if not size.isdigit() or int(size) > limit or "transfer-encoding" in request.headers:
                return fail("Upload one PDF up to 50 MB per request.", 413)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Cache-Control"] = "no-store"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'self'; base-uri 'none'"
        return response

    app.add_middleware(BaseHTTPMiddleware, dispatch=local_only)
    app.add_middleware(CORSMiddleware, allow_origins=ORIGINS,
                       allow_methods=["GET", "POST", "DELETE", "PATCH"], allow_headers=["Content-Type"])
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])

    async def handle_error(request, exc):
        if isinstance(exc, HTTPException):
            return fail(str(exc.detail), exc.status_code)
        if isinstance(exc, AppError):
            log.warning("Local service: %s", exc)
            return fail(str(exc), 503 if "Ollama" in str(exc) else 400)
        log.exception("Local request failed", exc_info=exc)
        return fail("Local operation failed. Check the server log.", 500)

    for error in (HTTPException, AppError, Exception):
        app.exception_handlers[error] = handle_error

    @endpoint("/api/health", "GET")
    def health(request: Request):
        return ok({"server": "FastAPI" if FastAPI else "Starlette", "ready": True})

    @endpoint("/api/overview", "GET")
    def overview(request: Request):
        store = request.app.state.store
        with store.lock, store.history.connect() as db:
            docs = metadata(store)
            count = db.execute("SELECT count(*) FROM turns").fetchone()[0]
            return ok(dict(documents=docs, conversations=store.history.chats(),
                           stats=dict(pdfs=len(docs), pages=sum(d["pages"] or 0 for d in docs),
                                      bytes=sum(d["size"] for d in docs), questions=count,
                                      indexed=sum(d["status"] == "Indexed" for d in docs))))

    @endpoint("/api/documents", "GET")
    def documents(request: Request):
        return ok(metadata(request.app.state.store))

    @endpoint("/api/documents/upload", "POST")
    async def upload(request: Request):
        async with request.form(max_files=1, max_fields=0) as form:
            file = form.get("file")
            name = getattr(file, "filename", None)
            if not name or len(name) > 160 or Path(name).is_reserved() or any(c in name for c in '\\/:*?"<>|\0'):
                raise HTTPException(400, "Choose a PDF with a plain filename.")
            if file.size is None or file.size > LIMIT:
                raise HTTPException(413, "Each PDF must be 50 MB or smaller.")
            added = await run_in_threadpool(request.app.state.store.index, name, await file.read())
            return ok({"added": added}, 201 if added else 200)

    @endpoint("/api/documents/{doc}/file", "GET")
    def pdf(request: Request):
        store = request.app.state.store
        item = find(store.documents(), request.path_params["doc"])
        path = store._file(item)
        if not path.is_file():
            raise HTTPException(404, "PDF missing.")
        return FileResponse(path, media_type="application/pdf", filename=item["name"],
                            content_disposition_type="inline")

    @endpoint("/api/documents/{doc}", "GET", "DELETE")
    def document(request: Request):
        store = request.app.state.store
        item = find(metadata(store), request.path_params["doc"])
        if request.method == "DELETE":
            store.delete(item["id"])
            return ok({"deleted": True})
        return ok(item)

    @endpoint("/api/chat", "POST")
    async def chat(request: Request):
        return await run_in_threadpool(submit, request.app.state.store, await parse(request, Question))

    @endpoint("/api/conversations", "GET")
    def conversations(request: Request):
        return ok(request.app.state.store.history.chats())

    @endpoint("/api/conversations/{key}", "GET", "PATCH", "DELETE")
    async def conversation(request: Request):
        history = request.app.state.store.history
        key = request.path_params["key"]
        title = await parse(request, Title) if request.method == "PATCH" else None

        def process():
            item = find(history.chats(), key)
            if request.method == "DELETE":
                history.delete_chat(key)
                return ok({"deleted": True})
            if title:
                history.rename(key, title.title)
                item["title"] = title.title
            return ok(dict(item, selected=history.scope(key), turns=[formatted(t) for t in history.turns(key)]))
        return await run_in_threadpool(process)

    @endpoint("/api/settings", "GET", "PATCH")
    async def settings(request: Request):
        history = request.app.state.store.history
        if request.method == "PATCH":
            prefs = await parse(request, Preferences)
            await run_in_threadpool(history.configure, **prefs.model_dump(exclude_unset=True))
        return ok(Preferences(**(await run_in_threadpool(history.settings))).model_dump())

    @endpoint("/api/ai/status", "GET")
    def status(request: Request):
        error = None
        try:
            llm.check()
        except AppError as exc:
            error = str(exc)
        try:
            vectors = request.app.state.store.db.count()
        except Exception:
            log.exception("Chroma unavailable")
            vectors = None
        return ok(dict(model=MODEL, error=error, cached=cached(), vectors=vectors))

    @endpoint("/api/ai/semantic", "POST")
    def semantic(request: Request):
        request.app.state.store.enable_semantic()
        return ok({"ready": True})

    if (DIST / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @endpoint("/{page:path}", "GET")
    def frontend(request: Request):
        if request.path_params["page"].startswith("api/"):
            raise HTTPException(404, "Unknown API path.")
        if not (DIST / "index.html").exists():
            raise HTTPException(503, "Build the frontend first.")
        return FileResponse(DIST / "index.html")

    return app


app = create_app()
