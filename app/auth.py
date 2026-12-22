"""Passwords and sign-in sessions, using only the standard library."""
import hashlib
import hmac
import secrets

import psycopg

SESSION_DAYS = 7


def hash_password(password: str, salt: bytes | None = None) -> str:
    """scrypt is slow and memory-hungry on purpose, which makes guessing expensive."""
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return f"{salt.hex()}:{digest.hex()}"


def password_matches(password: str, stored: str) -> bool:
    salt = bytes.fromhex(stored.split(":")[0])
    return hmac.compare_digest(hash_password(password, salt), stored)


def _fingerprint(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def start_session(conn: psycopg.Connection, user_id: int) -> str:
    """Return a new random token. Only its hash is stored, so a leaked table cannot be used to sign in."""
    token = secrets.token_urlsafe(32)
    conn.execute(
        "INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (%s, %s, now() + make_interval(days => %s))",
        (_fingerprint(token), user_id, SESSION_DAYS),
    )
    return token


def user_for(conn: psycopg.Connection, token: str | None) -> dict | None:
    if not token:
        return None
    return conn.execute(
        """SELECT u.id, u.email FROM sessions s JOIN users u ON u.id = s.user_id
           WHERE s.token_hash = %s AND s.expires_at > now()""",
        (_fingerprint(token),),
    ).fetchone()


def end_session(conn: psycopg.Connection, token: str) -> None:
    conn.execute("DELETE FROM sessions WHERE token_hash = %s", (_fingerprint(token),))
