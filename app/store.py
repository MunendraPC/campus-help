"""Save pages and search them."""
import math

import psycopg

# Both searches return this many candidates before they are combined.
CANDIDATES = 30

WORD_SEARCH = """
WITH question AS (
    -- Match any of the words (OR), then let ranking sort out the best passages.
    SELECT replace(plainto_tsquery('english', %(q)s)::text, '&', '|')::tsquery AS terms
)
SELECT c.id
FROM chunks c CROSS JOIN question
WHERE c.search @@ question.terms
ORDER BY ts_rank_cd(c.search, question.terms, 1) DESC, c.id
LIMIT %(limit)s
"""


def save_page(conn: psycopg.Connection, url: str, title: str, chunks: list[str]) -> None:
    """Insert a page, or replace its passages if it was saved before."""
    with conn.transaction():
        document = conn.execute(
            """INSERT INTO documents (url, title) VALUES (%s, %s)
               ON CONFLICT (url) DO UPDATE SET title = EXCLUDED.title, fetched_at = now()
               RETURNING id""",
            (url, title),
        ).fetchone()
        conn.execute("DELETE FROM chunks WHERE document_id = %s", (document["id"],))
        for position, body in enumerate(chunks):
            conn.execute(
                "INSERT INTO chunks (document_id, position, title, body) VALUES (%s, %s, %s, %s)",
                (document["id"], position, title, body),
            )


def word_matches(conn: psycopg.Connection, question: str) -> list[int]:
    rows = conn.execute(WORD_SEARCH, {"q": question, "limit": CANDIDATES}).fetchall()
    return [row["id"] for row in rows]


def meaning_matches(conn: psycopg.Connection, vector: list[float]) -> list[int]:
    # Comparing against every passage is fine for a few thousand. A larger site
    # would use a vector index such as pgvector.
    rows = conn.execute("SELECT id, embedding FROM chunks WHERE embedding IS NOT NULL").fetchall()
    # The model's vectors have length 1, so the dot product is the cosine similarity.
    rows.sort(key=lambda row: math.sumprod(vector, row["embedding"]), reverse=True)
    return [row["id"] for row in rows[:CANDIDATES]]


def combine(*rankings: list[int]) -> dict[int, float]:
    """Reciprocal rank fusion: a passage scores more the higher it sits in each list.

    Only positions are used, so the two searches do not need comparable scores.
    """
    scores: dict[int, float] = {}
    for ranking in rankings:
        for place, passage_id in enumerate(ranking, start=1):
            scores[passage_id] = scores.get(passage_id, 0.0) + 1 / (60 + place)
    return scores


def search(conn: psycopg.Connection, question: str, limit: int = 5, vector: list[float] | None = None) -> list[dict]:
    """Best passages by words, plus by meaning when a question vector is given."""
    rankings = [word_matches(conn, question)]
    if vector is not None:
        rankings.append(meaning_matches(conn, vector))
    scores = combine(*rankings)
    if not scores:
        return []
    rows = conn.execute(
        """SELECT c.id, d.url, d.title, c.body AS passage
           FROM chunks c JOIN documents d ON d.id = c.document_id WHERE c.id = ANY(%s)""",
        (list(scores),),
    ).fetchall()
    rows.sort(key=lambda row: (-scores[row["id"]], row["id"]))
    results: list[dict] = []
    per_page: dict[str, int] = {}
    for row in rows:
        # At most two passages per page, so one long page cannot crowd out the others.
        if per_page.get(row["url"], 0) == 2:
            continue
        per_page[row["url"]] = per_page.get(row["url"], 0) + 1
        score = scores[row.pop("id")]
        results.append({**row, "score": score})
        if len(results) == limit:
            break
    return results


def with_following_text(conn: psycopg.Connection, results: list[dict]) -> list[dict]:
    """Add the next passage of the same page to each result.

    Search often matches the top of a page while the actual steps come right
    after it, so the model needs a little more than the matching part.
    """
    for result in results:
        following = conn.execute(
            """SELECT c.body FROM chunks c JOIN documents d ON d.id = c.document_id
               WHERE d.url = %s AND c.position > (
                   SELECT position FROM chunks WHERE document_id = d.id AND body = %s LIMIT 1)
               ORDER BY c.position LIMIT 1""",
            (result["url"], result["passage"]),
        ).fetchone()
        if following:
            result["passage"] += "\n" + following["body"]
    return results


def counts(conn: psycopg.Connection) -> dict:
    return conn.execute(
        "SELECT (SELECT count(*) FROM documents) AS pages, (SELECT count(*) FROM chunks) AS passages"
    ).fetchone()
