"""Database connection and tables."""
import os
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

ENV_FILE = Path(__file__).resolve().parent.parent / ".env"

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    id         SERIAL PRIMARY KEY,
    url        TEXT NOT NULL UNIQUE,
    title      TEXT NOT NULL,
    fetched_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- A page is split into short passages so an answer can point at the exact part.
CREATE TABLE IF NOT EXISTS chunks (
    id          SERIAL PRIMARY KEY,
    document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    position    INTEGER NOT NULL,
    title       TEXT NOT NULL,
    body        TEXT NOT NULL,
    -- Postgres keeps this search column up to date; title words count for more.
    search      TSVECTOR GENERATED ALWAYS AS (
        setweight(to_tsvector('english', title), 'A') ||
        setweight(to_tsvector('english', body), 'B')
    ) STORED
);

-- The passage's meaning as a list of numbers (see app/embed.py).
ALTER TABLE chunks ADD COLUMN IF NOT EXISTS embedding REAL[];

CREATE INDEX IF NOT EXISTS chunks_search ON chunks USING GIN (search);

CREATE TABLE IF NOT EXISTS users (
    id            SERIAL PRIMARY KEY,
    email         TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE IF NOT EXISTS conversations (
    id      SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS messages (
    id              SERIAL PRIMARY KEY,
    conversation_id INTEGER NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    question        TEXT NOT NULL,
    answered        BOOLEAN NOT NULL,
    answer          TEXT NOT NULL,
    sources         JSONB NOT NULL
);
"""


def database_url() -> str:
    if url := os.environ.get("DATABASE_URL"):
        return url
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text().splitlines():
            if line.startswith("DATABASE_URL="):
                return line.split("=", 1)[1]
    raise RuntimeError("Set DATABASE_URL, or run: python scripts/localdb.py start")


def connect() -> psycopg.Connection:
    return psycopg.connect(database_url(), row_factory=dict_row)


def create_tables(conn: psycopg.Connection) -> None:
    conn.execute(SCHEMA)
    conn.commit()
