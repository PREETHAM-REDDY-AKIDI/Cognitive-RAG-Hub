"""
SQLite persistence layer for conversation history.
Tables:
  conversations(id, title, created_at, provider, model, search_type)
  messages(id, conversation_id, role, content, sources_json, scores_json, timestamp)
"""
import json
import sqlite3
import uuid
from datetime import datetime
from typing import Optional

DB_PATH = "conversations.db"


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db() -> None:
    with _connect() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS conversations (
                id          TEXT PRIMARY KEY,
                title       TEXT NOT NULL,
                created_at  TEXT NOT NULL,
                provider    TEXT NOT NULL,
                model       TEXT NOT NULL,
                search_type TEXT NOT NULL DEFAULT 'similarity'
            );

            CREATE TABLE IF NOT EXISTS messages (
                id               TEXT PRIMARY KEY,
                conversation_id  TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
                role             TEXT NOT NULL CHECK(role IN ('user','ai')),
                content          TEXT NOT NULL,
                sources_json     TEXT,
                scores_json      TEXT,
                timestamp        TEXT NOT NULL
            );
        """)


# ── Conversations ─────────────────────────────────────────────────────────────

def create_conversation(
    title: str,
    provider: str,
    model: str,
    search_type: str = "similarity",
) -> dict:
    cid = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()
    with _connect() as conn:
        conn.execute(
            "INSERT INTO conversations VALUES (?,?,?,?,?,?)",
            (cid, title, now, provider, model, search_type),
        )
    return {"id": cid, "title": title, "created_at": now, "provider": provider, "model": model, "search_type": search_type}


def list_conversations() -> list[dict]:
    with _connect() as conn:
        rows = conn.execute(
            "SELECT * FROM conversations ORDER BY created_at DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def delete_conversation(cid: str) -> bool:
    with _connect() as conn:
        cur = conn.execute("DELETE FROM conversations WHERE id=?", (cid,))
    return cur.rowcount > 0


def update_conversation_title(cid: str, title: str) -> bool:
    with _connect() as conn:
        cur = conn.execute("UPDATE conversations SET title=? WHERE id=?", (title, cid))
    return cur.rowcount > 0


# ── Messages ──────────────────────────────────────────────────────────────────

def add_message(
    conversation_id: str,
    role: str,
    content: str,
    sources: Optional[list] = None,
    scores: Optional[dict] = None,
) -> dict:
    mid = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()
    with _connect() as conn:
        conn.execute(
            "INSERT INTO messages VALUES (?,?,?,?,?,?,?)",
            (
                mid,
                conversation_id,
                role,
                content,
                json.dumps(sources) if sources else None,
                json.dumps(scores) if scores else None,
                now,
            ),
        )
    return {
        "id": mid,
        "conversation_id": conversation_id,
        "role": role,
        "content": content,
        "sources": sources,
        "scores": scores,
        "timestamp": now,
    }


def get_messages(conversation_id: str) -> list[dict]:
    with _connect() as conn:
        rows = conn.execute(
            "SELECT * FROM messages WHERE conversation_id=? ORDER BY timestamp ASC",
            (conversation_id,),
        ).fetchall()
    result = []
    for r in rows:
        d = dict(r)
        d["sources"] = json.loads(d["sources_json"]) if d["sources_json"] else []
        d["scores"]  = json.loads(d["scores_json"])  if d["scores_json"]  else None
        del d["sources_json"]
        del d["scores_json"]
        result.append(d)
    return result
