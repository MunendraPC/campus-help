"""Download public NAU pages into the database: python -m app.ingest

Only the sections listed below are visited, robots.txt is obeyed, and there is a
pause between requests so the university's servers are not strained.
"""
import time
from collections import deque
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import httpx

from . import db, embed, store
from .pages import read_page, split_into_chunks

SEEDS = [
    "https://in.nau.edu/campus-living/",
    "https://in.nau.edu/registrar/",
    "https://in.nau.edu/dining/",
    "https://in.nau.edu/university-transit-services/",
    "https://in.nau.edu/office-scholarships-financial-aid/",
    "https://in.nau.edu/career/",
    "https://in.nau.edu/campus-health-services/",
    "https://in.nau.edu/library-cline/",
    "https://in.nau.edu/isss/",
    "https://nau.edu/college-engineering/",
    "https://nau.edu/admissions/",
    "https://nau.edu/fees/",
]
AGENT = "CampusHelpStudentProject"
PAGES_PER_SECTION = 30
# Sections students ask about most can have a higher limit.
LARGER_SECTIONS = {"https://in.nau.edu/isss/": 100}
SKIP_ENDINGS = (".pdf", ".jpg", ".png", ".docx", ".xlsx", ".zip", ".mp4")


def allowed(url: str, cache: dict) -> bool:
    host = "{0.scheme}://{0.netloc}".format(urlsplit(url))
    if host not in cache:
        rules = RobotFileParser()
        response = httpx.get(host + "/robots.txt", headers={"User-Agent": AGENT}, follow_redirects=True, timeout=20)
        rules.parse(response.text.splitlines() if response.status_code == 200 else [])
        cache[host] = rules
    return cache[host].can_fetch(AGENT, url)


def crawl_section(client: httpx.Client, conn, seed: str, seen: set, robots: dict) -> int:
    queue, saved = deque([seed]), 0
    while queue and saved < LARGER_SECTIONS.get(seed, PAGES_PER_SECTION):
        url = queue.popleft()
        if url in seen:
            continue
        seen.add(url)
        if not allowed(url, robots):
            continue
        time.sleep(0.5)
        try:
            response = client.get(url)
        except httpx.HTTPError as error:
            print(f"  skipped {url}: {error.__class__.__name__}")
            continue
        final = str(response.url)
        is_page = "text/html" in response.headers.get("content-type", "")
        if response.status_code != 200 or not is_page or not final.startswith(seed):
            continue
        title, lines, links = read_page(response.text, final)
        chunks = split_into_chunks(lines)
        if chunks and sum(map(len, chunks)) > 200:
            store.save_page(conn, final, title, chunks)
            seen.add(final)
            saved += 1
        queue.extend(
            link for link in links
            if link.startswith(seed) and "?" not in link and not link.lower().endswith(SKIP_ENDINGS)
        )
    return saved


def main() -> None:
    seen: set[str] = set()
    robots: dict = {}
    with db.connect() as conn, httpx.Client(headers={"User-Agent": AGENT}, follow_redirects=True, timeout=20) as client:
        conn.autocommit = True
        db.create_tables(conn)
        for seed in SEEDS:
            print(f"{seed}: {crawl_section(client, conn, seed, seen, robots)} pages", flush=True)
        print(store.counts(conn))
        print(f"embedded {embed.embed_missing(conn)} passages")


if __name__ == "__main__":
    main()
