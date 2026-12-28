import json
import re
from hashlib import sha256
from itertools import batched, chain
from threading import RLock

import chromadb
from chromadb.config import Settings
from config.settings import DATA, BATCH, TOP_K, RAG_CANDIDATES, AppError
from core.embeddings import cached, encode, get_model
from core.pdf_processor import pages
from core.text_chunker import chunks
from core.workspace import Workspace


def plain_chunks(page, doc):
    """Word windows for local search on machines without the MiniLM weights."""
    name, number, text = page
    words = list(re.finditer(r"\S+", text))
    for start in range(0, len(words), 150):
        last = min(start + 180, len(words))
        yield (text[words[start].start():words[last - 1].end()],
               dict(filename=name, page=number, document_id=doc, chunk_id=f"{doc}:{number}:{start}"))
        if last == len(words):
            break


class Store:
    def __init__(self, root=DATA):
        self.lock = RLock()
        self.uploads = root / "uploads"
        self.uploads.mkdir(parents=True, exist_ok=True)
        self.history = Workspace(root)
        self.client = chromadb.PersistentClient(
            path=str(root / "chroma_db"), settings=Settings(anonymized_telemetry=False))
        self.db = self.client.get_or_create_collection(
            "college_minilm_v1", embedding_function=None, metadata={"hnsw:space": "cosine"})
        for marker in self.uploads.glob("*/.deleting"):
            self._finish_delete(marker)
        for pending in self.uploads.glob("*/.pending"):
            self._rollback(pending.parent)
        # Import previous versions' manifests without re-embedding their PDFs.
        for file in self.documents():
            if "semantic" not in file:
                self._import_legacy(file)

    def documents(self):
        with self.lock:
            return [dict(json.loads(p.read_text(encoding="utf8")), id=p.parent.name)
                    for p in sorted(self.uploads.glob("*/.indexed"), key=lambda p: -p.stat().st_mtime)]

    def _file(self, item):
        doc, name = item["id"], item["name"]
        if not re.fullmatch("[0-9a-f]{64}", doc):
            raise AppError("Invalid document ID.")
        folder = self.uploads / doc
        path = folder / name
        if (folder.resolve().parent != self.uploads.resolve() or folder.is_junction()
                or folder.is_symlink() or path.parent != folder or path.name != name
                or not name.lower().endswith(".pdf") or ":" in name or path.is_symlink()):
            raise AppError("Unexpected PDF location. Check the uploads directory.")
        return path

    @staticmethod
    def _publish(folder, info):
        tmp = folder / ".writing"
        tmp.write_text(json.dumps(info), encoding="utf8")
        tmp.replace(folder / ".indexed")

    def _import_legacy(self, item):
        with self.history.connect() as sql:
            sql.execute("DELETE FROM passages WHERE document_id=?", (item["id"],))
            for offset in range(0, item["chunks"], 128):
                old = self.db.get(where={"document_id": item["id"]}, limit=128, offset=offset)
                sql.executemany("INSERT INTO passages VALUES (?,?,?,?)",
                                [(t, item["id"], m["chunk_id"], m["page"])
                                 for t, m in zip(old["documents"], old["metadatas"])])
        self._publish(self._file(item).parent, dict(item, semantic=True))

    def _rollback(self, folder):
        marker = folder / ".indexed"
        if marker.exists() and json.loads(marker.read_text(encoding="utf8")).get("semantic"):
            (folder / ".pending").unlink(missing_ok=True)
            return
        self.db.delete(where={"document_id": folder.name})
        if not (folder / ".indexed").exists():
            self.history.remove_passages(folder.name)
            for path in folder.glob("*.pdf"):
                if sha256(path.read_bytes()).hexdigest() == folder.name:
                    path.unlink()
        (folder / ".pending").unlink(missing_ok=True)

    def index(self, name, data, *, upgrade=False):
        doc = sha256(data).hexdigest()
        folder = self.uploads / doc
        with self.lock:
            if (folder / ".indexed").exists() and not upgrade:
                return False
            source = pages(name, data)
            first = next(source)
            path = self._file(dict(id=doc, name=name))
            model = get_model() if upgrade or cached() else None
            folder.mkdir(exist_ok=True)
            pending = folder / ".pending"
            pending.touch()
            count = 0
            try:
                with self.history.connect() as sql:
                    sql.execute("DELETE FROM passages WHERE document_id=?", (doc,))
                    for page in chain([first], source):
                        parts = chunks(page, doc, model) if model else plain_chunks(page, doc)
                        for batch in batched(parts, BATCH):
                            if model:
                                texts, metadata = zip(*batch)
                                self.db.upsert(ids=[m["chunk_id"] for m in metadata],
                                               documents=list(texts), metadatas=list(metadata),
                                               embeddings=encode(model, list(texts)))
                            sql.executemany("INSERT INTO passages VALUES (?,?,?,?)",
                                            [(t, doc, m["chunk_id"], m["page"]) for t, m in batch])
                            count += len(batch)
                    if not count:
                        raise AppError("No usable text found in this document.")
                    if not upgrade:
                        path.write_bytes(data)
                self._publish(folder, dict(name=name, chunks=count, size=len(data), semantic=bool(model)))
            except Exception:
                self._rollback(folder)
                raise
            pending.unlink()
            return True

    def enable_semantic(self):
        with self.lock:
            get_model(download=True)
            for item in self.documents():
                if not item["semantic"]:
                    data = self._file(item).read_bytes()
                    if sha256(data).hexdigest() != item["id"]:
                        raise AppError("A stored PDF has changed. Remove it and upload the new copy.")
                    self.index(item["name"], data, upgrade=True)

    def delete(self, doc):
        with self.lock:
            item = next((f for f in self.documents() if f["id"] == doc), None)
            if not item:
                raise AppError("Document no longer available.")
            folder = self._file(item).parent
            marker = folder / ".deleting"
            (folder / ".indexed").replace(marker)
            self._finish_delete(marker)

    def _finish_delete(self, marker):
        item = dict(json.loads(marker.read_text(encoding="utf8")), id=marker.parent.name)
        path = self._file(item)
        self.db.delete(where={"document_id": item["id"]})
        self.history.remove_passages(item["id"], redact=True)
        path.unlink(missing_ok=True)
        marker.unlink()
        if not any(marker.parent.iterdir()):
            marker.parent.rmdir()

    def search(self, question, selected=None):
        with self.lock:
            docs = {d["id"]: d for d in self.documents() if not selected or d["id"] in selected}
            if not docs:
                raise AppError("Add a text PDF to the library before asking a question.")
            lexical = [dict(row, filename=docs[row["document_id"]]["name"])
                       for row in self.history.keywords(question, selected) if row["document_id"] in docs]
            ids = [k for k, v in docs.items() if v["semantic"]]
            if not ids:
                return lexical, None
            model = get_model()
            if len(model.tokenizer.encode(question)) > model.max_seq_length:
                raise AppError("Please shorten your question to fit the embedding model.")
            result = self.db.query(query_embeddings=encode(model, [question]),
                                   where={"document_id": {"$in": ids}},
                                   n_results=min(RAG_CANDIDATES, sum(docs[k]["chunks"] for k in ids)))
            return lexical, result
