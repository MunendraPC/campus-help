"""Judge one answer. Kept separate from the runner so it can be tested."""
import re


def contains(text: str, phrase: str) -> bool:
    """Whole-word match, so "no" does not match "know" or "not"."""
    start = r"\b" if phrase[0].isalnum() else ""
    end = r"\b" if phrase[-1].isalnum() else ""
    return re.search(start + re.escape(phrase) + end, text, re.IGNORECASE) is not None


def judge(item: dict, result: dict) -> str:
    """Return correct, wrong, missed (should have answered) or made_up (should not have)."""
    if item["facts"] is None:
        return "made_up" if result["answered"] else "correct"
    if not result["answered"]:
        return "missed"
    # Every group of facts must appear; any one spelling within a group is enough.
    found = all(any(contains(result["answer"], option) for option in group) for group in item["facts"])
    return "correct" if found else "wrong"


def found_the_page(item: dict, passages: list[dict]) -> bool | None:
    """Did search return a page that holds the answer? None if there is no such page."""
    if not item["pages"]:
        return None
    return any(part in passage["url"] for passage in passages for part in item["pages"])
