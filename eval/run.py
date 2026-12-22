"""Score the assistant on the question set: python -m eval.run [label] [question file]"""
import json
import sys
import time
from collections import Counter
from pathlib import Path

from app import answer, db, embed, store

from .scoring import found_the_page, judge

HERE = Path(__file__).parent


def main(label: str, question_file: str) -> None:
    questions = json.loads((HERE / question_file).read_text(encoding="utf-8"))
    rows = []
    with db.connect() as conn:
        for number, item in enumerate(questions, start=1):
            passages = store.with_following_text(conn, store.search(conn, item["q"], limit=6, vector=embed.query_vector(item["q"])))
            start = time.time()
            try:
                result = answer.write_answer(item["q"], passages)
                verdict = judge(item, result)
            except answer.ModelUnavailable as error:
                result, verdict = {"answered": False, "answer": str(error), "sources": []}, "error"
            rows.append({
                "question": item["q"], "verdict": verdict, "found_page": found_the_page(item, passages),
                "seconds": round(time.time() - start, 1), "answer": result["answer"],
                "sources": [s["url"] for s in result["sources"]],
            })
            print(f"{number:2}/{len(questions)} {verdict:8} {rows[-1]['seconds']:5}s  {item['q']}", flush=True)

    verdicts = Counter(row["verdict"] for row in rows)
    searched = [row["found_page"] for row in rows if row["found_page"] is not None]
    summary = {
        "model": answer.MODEL,
        "questions": len(rows),
        **{name: verdicts[name] for name in ["correct", "wrong", "missed", "made_up", "error"]},
        "search_found_page": f"{sum(searched)}/{len(searched)}",
        "median_seconds": sorted(row["seconds"] for row in rows)[len(rows) // 2],
    }
    (HERE / "results").mkdir(exist_ok=True)
    out = HERE / "results" / f"{label}.json"
    out.write_text(json.dumps({"summary": summary, "rows": rows}, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    arguments = sys.argv[1:]
    main(arguments[0] if arguments else "latest", arguments[1] if len(arguments) > 1 else "questions.json")
