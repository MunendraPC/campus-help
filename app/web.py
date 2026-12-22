"""The routes the website uses: accounts, chat and history."""
import os
import time
from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, HTTPException, Response
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field

from . import answer, auth, store
from .deps import Conn, Embedder, Model

router = APIRouter(prefix="/api")

COOKIE = "session"
MAX_FAILURES, WINDOW_SECONDS = 5, 300
failures: dict[str, list[float]] = {}  # in memory: resets when the server restarts
# Checked when the email is unknown, so a wrong email takes as long as a wrong password.
DUMMY_HASH = auth.hash_password("not a real password")


class Credentials(BaseModel):
    email: str = Field(max_length=200, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=8, max_length=200)


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=300)
    conversation_id: int | None = None


def current_user(conn: Conn, session: Annotated[str | None, Cookie()] = None) -> dict:
    user = auth.user_for(conn, session)
    if not user:
        raise HTTPException(status_code=401, detail="Please sign in.")
    return user


User = Annotated[dict, Depends(current_user)]


def sign_in(conn, response: Response, user_id: int) -> None:
    response.set_cookie(
        COOKIE,
        auth.start_session(conn, user_id),
        max_age=auth.SESSION_DAYS * 24 * 3600,
        httponly=True,  # page scripts cannot read it
        samesite="lax",  # other sites cannot send it with their POSTs
        secure=os.environ.get("COOKIE_SECURE") == "1",  # turn on when served over HTTPS
    )


@router.post("/register", status_code=201)
def register(body: Credentials, conn: Conn, response: Response):
    email = body.email.lower()
    user = conn.execute(
        "INSERT INTO users (email, password_hash) VALUES (%s, %s) ON CONFLICT (email) DO NOTHING RETURNING id",
        (email, auth.hash_password(body.password)),
    ).fetchone()
    if not user:
        raise HTTPException(status_code=409, detail="That email already has an account.")
    sign_in(conn, response, user["id"])
    return {"email": email}


@router.post("/login")
def login(body: Credentials, conn: Conn, response: Response):
    email = body.email.lower()
    now = time.monotonic()
    recent = [moment for moment in failures.get(email, []) if now - moment < WINDOW_SECONDS]
    if len(recent) >= MAX_FAILURES:
        raise HTTPException(status_code=429, detail="Too many attempts. Try again in a few minutes.")
    user = conn.execute("SELECT id, password_hash FROM users WHERE email = %s", (email,)).fetchone()
    correct = auth.password_matches(body.password, user["password_hash"] if user else DUMMY_HASH)
    if not user or not correct:
        failures[email] = [*recent, now]
        raise HTTPException(status_code=401, detail="Wrong email or password.")
    failures.pop(email, None)
    sign_in(conn, response, user["id"])
    return {"email": email}


@router.post("/logout", status_code=204)
def logout(conn: Conn, response: Response, session: Annotated[str | None, Cookie()] = None):
    if session:
        auth.end_session(conn, session)
    response.delete_cookie(COOKIE)


@router.get("/me")
def me(user: User):
    return {"email": user["email"]}


def own_conversation(conn, conversation_id: int, user: dict) -> None:
    """404 for someone else's conversation too, so ids reveal nothing."""
    found = conn.execute(
        "SELECT 1 FROM conversations WHERE id = %s AND user_id = %s", (conversation_id, user["id"])
    ).fetchone()
    if not found:
        raise HTTPException(status_code=404, detail="Conversation not found.")


@router.get("/conversations")
def conversations(conn: Conn, user: User):
    return conn.execute(
        "SELECT id, title FROM conversations WHERE user_id = %s ORDER BY id DESC LIMIT 50", (user["id"],)
    ).fetchall()


@router.get("/conversations/{conversation_id}")
def messages(conversation_id: int, conn: Conn, user: User):
    own_conversation(conn, conversation_id, user)
    return conn.execute(
        "SELECT id, question, answered, answer, sources FROM messages WHERE conversation_id = %s ORDER BY id",
        (conversation_id,),
    ).fetchall()


@router.post("/ask")
def ask(body: Question, conn: Conn, user: User, to_vector: Embedder, ask_model: Model):
    if body.conversation_id is not None:
        own_conversation(conn, body.conversation_id, user)
    q = body.question
    passages = store.with_following_text(conn, store.search(conn, q, limit=6, vector=to_vector(q)))
    try:
        result = answer.write_answer(q, passages, ask_model)
    except answer.ModelUnavailable as error:
        raise HTTPException(status_code=503, detail="The answer model is not running.") from error
    conversation_id = body.conversation_id
    if conversation_id is None:
        conversation_id = conn.execute(
            "INSERT INTO conversations (user_id, title) VALUES (%s, %s) RETURNING id", (user["id"], q[:60])
        ).fetchone()["id"]
    message = conn.execute(
        """INSERT INTO messages (conversation_id, question, answered, answer, sources)
           VALUES (%s, %s, %s, %s, %s) RETURNING id, question, answered, answer, sources""",
        (conversation_id, q, result["answered"], result["answer"], Jsonb(result["sources"])),
    ).fetchone()
    return {"conversation_id": conversation_id, "message": message}
