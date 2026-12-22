"""Turn text into vectors that capture meaning: python -m app.embed

Texts with similar meaning get vectors pointing in similar directions, even when
they share no words ("diploma" and "apply for graduation").
"""
import os

import httpx

from . import db

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
MODEL = os.environ.get("OLLAMA_EMBED_MODEL", "nomic-embed-text")
BATCH = 32


def embed(texts: list[str], kind: str) -> list[list[float]]:
    """kind is "search_document" or "search_query"; this model expects to be told which."""
    response = httpx.post(
        f"{OLLAMA_URL}/api/embed",
        json={"model": MODEL, "input": [f"{kind}: {text}" for text in texts]},
        timeout=120,
    )
    response.raise_for_status()
    return response.json()["embeddings"]


def query_vector(question: str) -> list[float] | None:
    """None if the model cannot be reached, so search can still work on words alone."""
    try:
        return embed([question], "search_query")[0]
    except (httpx.HTTPError, KeyError, ValueError):
        return None


def embed_missing(conn) -> int:
    """Create vectors for passages that do not have one yet."""
    rows = conn.execute("SELECT id, title, body FROM chunks WHERE embedding IS NULL ORDER BY id").fetchall()
    for start in range(0, len(rows), BATCH):
        batch = rows[start : start + BATCH]
        vectors = embed([f"{row['title']}\n{row['body']}" for row in batch], "search_document")
        for row, vector in zip(batch, vectors, strict=True):
            conn.execute("UPDATE chunks SET embedding = %s WHERE id = %s", (vector, row["id"]))
    return len(rows)


if __name__ == "__main__":
    with db.connect() as connection:
        connection.autocommit = True
        db.create_tables(connection)
        print(f"embedded {embed_missing(connection)} passages")
