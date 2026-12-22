"""The web server: python -m uvicorn app.main:app --reload"""
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Query
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import db, store, web
from .deps import Conn, Embedder, connection, embedder, model  # noqa: F401  (tests override these)

SITE = Path(__file__).resolve().parent.parent / "web" / "dist"


class Passage(BaseModel):
    url: str
    title: str
    passage: str
    score: float


class SearchResponse(BaseModel):
    question: str
    results: list[Passage]


@asynccontextmanager
async def lifespan(_: FastAPI):
    with db.connect() as conn:
        db.create_tables(conn)
    yield


app = FastAPI(title="Campus Help (unofficial student project)", lifespan=lifespan)
app.include_router(web.router)


@app.get("/health")
def health(conn: Conn):
    return {"status": "ok", **store.counts(conn)}


@app.get("/search", response_model=SearchResponse)
def search(
    conn: Conn,
    to_vector: Embedder,
    q: Annotated[str, Query(min_length=3, max_length=300)],
    limit: Annotated[int, Query(ge=1, le=20)] = 5,
):
    return SearchResponse(question=q, results=store.search(conn, q, limit, to_vector(q)))


# The built website, if there is one. Mounted last so it does not hide the routes above.
if SITE.exists():
    app.mount("/", StaticFiles(directory=SITE, html=True), name="site")
