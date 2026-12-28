"""Local search index, conversations and preferences."""
from contextlib import contextmanager
import json
import re
import sqlite3
from uuid import uuid4

from config.settings import AppError

STOP = set("how why what where who when which is are on in of to by do does did a an at as the and or from for about my this that these those it me tell can you explain please give describe notes pdf document".split())


def terms(text):
    return list(dict.fromkeys(w for w in re.findall(r"[^\W_]+", text.casefold())
                              if w not in STOP and len(w) > 1))[:32]


class Workspace:
    def __init__(self, root):
        self.path = root / "study.sqlite3"
        with self.connect() as db:
            db.executescript("""
                CREATE VIRTUAL TABLE IF NOT EXISTS passages USING fts5(
                  text, document_id UNINDEXED, chunk_id UNINDEXED, page UNINDEXED,
                  tokenize='porter unicode61');
                CREATE TABLE IF NOT EXISTS conversations(
                  id TEXT PRIMARY KEY, title TEXT NOT NULL, updated TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS turns(
                  id INTEGER PRIMARY KEY, chat TEXT REFERENCES conversations(id) ON DELETE CASCADE,
                  question TEXT, answer TEXT, sources TEXT, mode TEXT);
                CREATE INDEX IF NOT EXISTS turns_chat ON turns(chat, id);
                CREATE TABLE IF NOT EXISTS preferences(key TEXT PRIMARY KEY, value TEXT);
                CREATE TABLE IF NOT EXISTS scopes(
                  chat TEXT PRIMARY KEY REFERENCES conversations(id) ON DELETE CASCADE,
                  selection TEXT NOT NULL);
            """)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=15)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys=ON")
            with db:
                yield db
        finally:
            db.close()

    def settings(self):
        with self.connect() as db:
            return {key: json.loads(value) for key, value in db.execute("SELECT * FROM preferences")}

    def configure(self, **values):
        with self.connect() as db:
            db.executemany("INSERT OR REPLACE INTO preferences VALUES (?,?)",
                           [(k, json.dumps(v)) for k, v in values.items()])

    def chats(self):
        with self.connect() as db:
            return [dict(row) for row in db.execute(
                "SELECT * FROM conversations ORDER BY updated DESC, rowid DESC")]

    def turns(self, chat):
        with self.connect() as db:
            return [dict(row) | {"sources": json.loads(row["sources"])} for row in db.execute(
                "SELECT * FROM turns WHERE chat=? ORDER BY id", (chat,))]

    def scope(self, chat):
        with self.connect() as db:
            row = db.execute("SELECT selection FROM scopes WHERE chat=?", (chat,)).fetchone()
            return json.loads(row[0]) if row else []

    def save(self, chat, question, answer, sources, mode, selected=None):
        with self.connect() as db:
            if chat is None:
                chat = uuid4().hex
                db.execute("INSERT INTO conversations VALUES (?, ?, strftime('%Y-%m-%d %H:%M:%f','now'))",
                           (chat, " ".join(question.split())[:64]))
            elif not db.execute("UPDATE conversations SET updated=strftime('%Y-%m-%d %H:%M:%f','now') WHERE id=?",
                                (chat,)).rowcount:
                raise AppError("This conversation was removed. Start a new chat.")
            db.execute("INSERT INTO turns(chat,question,answer,sources,mode) VALUES (?,?,?,?,?)",
                       (chat, question, answer, json.dumps(sources), mode))
            db.execute("INSERT OR REPLACE INTO scopes VALUES (?,?)", (chat, json.dumps(selected or [])))
        return chat

    def rename(self, chat, title):
        if not title.strip():
            raise AppError("Enter a title.")
        with self.connect() as db:
            db.execute("UPDATE conversations SET title=? WHERE id=?", (title.strip()[:80], chat))

    def delete_chat(self, chat):
        with self.connect() as db:
            db.execute("DELETE FROM conversations WHERE id=?", (chat,))

    def remove_passages(self, doc, redact=False):
        with self.connect() as db:
            db.execute("DELETE FROM passages WHERE document_id=?", (doc,))
            if redact:
                for row in db.execute("SELECT id, sources FROM turns WHERE instr(sources, ?)>0", (doc,)):
                    sources = json.loads(row["sources"])
                    for source in sources:
                        if source["document_id"] == doc:
                            source.pop("text", None)
                    db.execute("UPDATE turns SET sources=? WHERE id=?", (json.dumps(sources), row["id"]))

    def keywords(self, query, selected):
        words = terms(query)
        if not words:
            return []
        filters, args = "", [" OR ".join(f'"{word}"' for word in words)]
        if selected:
            filters = " AND document_id IN (" + ",".join("?" for _ in selected) + ")"
            args.extend(selected)
        with self.connect() as db:
            return [dict(r) for r in db.execute(
                "SELECT text,document_id,chunk_id,page FROM passages WHERE passages MATCH ?"
                + filters + " ORDER BY rank LIMIT 12", args)]
