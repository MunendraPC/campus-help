"""Things the routes are given. Tests swap these for fakes."""
from collections.abc import Callable
from typing import Annotated

import psycopg
from fastapi import Depends

from . import answer, db, embed


def connection():
    # One connection per request keeps things simple; a pool can come later.
    # autocommit: each change is saved before the response reaches the browser.
    with db.connect() as conn:
        conn.autocommit = True
        yield conn


def embedder():
    return embed.query_vector


def model():
    return answer.ask_model


Conn = Annotated[psycopg.Connection, Depends(connection)]
Embedder = Annotated[Callable[[str], list[float] | None], Depends(embedder)]
Model = Annotated[Callable[[str], dict], Depends(model)]
