"""Turn a web page into a title, clean passages and links."""
from urllib.parse import urldefrag, urljoin

from bs4 import BeautifulSoup

NOISE = ["script", "style", "noscript", "nav", "header", "footer", "aside", "form", "svg", "button"]
BLOCKS = ["h1", "h2", "h3", "h4", "p", "li", "td", "th", "dt", "dd"]


def read_page(html: str, url: str) -> tuple[str, list[str], list[str]]:
    """Return (title, lines of text, links)."""
    soup = BeautifulSoup(html, "html.parser")
    links = [urldefrag(urljoin(url, a["href"]))[0] for a in soup.find_all("a", href=True)]
    title = soup.title.get_text(" ", strip=True) if soup.title else url
    for tag in soup(NOISE):
        tag.decompose()
    main = soup.find("main") or soup.find(id="main-content") or soup.body or soup
    lines: list[str] = []
    for block in main.find_all(BLOCKS):
        # A list item that contains paragraphs would otherwise be counted twice.
        if block.find(BLOCKS):
            continue
        text = " ".join(block.get_text(" ", strip=True).split())
        if text and (not lines or lines[-1] != text):
            lines.append(text)
    return title, lines, links


def split_into_chunks(lines: list[str], size: int = 900, overlap: int = 1) -> list[str]:
    """Group lines into passages of about `size` characters.

    The last `overlap` lines are repeated at the start of the next passage, so a
    heading or sentence is not separated from the text that explains it.
    """
    chunks: list[str] = []
    current: list[str] = []
    fresh = 0  # lines in `current` that no earlier chunk contains
    for line in lines:
        current.append(line)
        fresh += 1
        if sum(len(part) + 1 for part in current) >= size:
            chunks.append("\n".join(current))
            current = current[-overlap:] if overlap else []
            fresh = 0
    if fresh:
        chunks.append("\n".join(current))
    return chunks
