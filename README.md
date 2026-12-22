# Campus Help (unofficial student project)

Answers student questions from public NAU web pages and links to the source.
Not affiliated with or endorsed by Northern Arizona University.

![tests](https://github.com/MunendraPC/campus-help/actions/workflows/tests.yml/badge.svg)

**Status:** stage 4 of 5. A website with accounts and chat history, running on your own computer. No live link yet.

## Run it

Needs Python, Node.js, PostgreSQL and [Ollama](https://ollama.com). From this folder, in PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python scripts\localdb.py start
.venv\Scripts\python -m app.ingest
ollama pull qwen3:4b
ollama pull nomic-embed-text
.venv\Scripts\python -m app.embed
cd web; npm install; npm run build; cd ..
.venv\Scripts\python -m uvicorn app.main:app --port 8010
```

Then open http://127.0.0.1:8010, create an account and ask. An answer can take up to half a minute on a laptop GPU. Run tests with `.venv\Scripts\python -m pytest`.

## Stages

1. Backend: collect pages, store them, search them (done)
2. An AI model writes an answer from the passages, cites them, and says when it does not know (done)
3. A set of real student questions that scores the results (done)
4. React front end with sign-in (done)
5. Docker, automatic checks on GitHub (done), live link

## Measured accuracy (qwen3:4b)

| Question set | Word search | Word + meaning search |
|---|---|---|
| 34 questions worded like the pages: correct | 33 | 32 |
| 12 questions worded like students talk: correct | 6 | 8 |
| Right page found (both sets) | 34 of 39 | 36 of 39 |

Run them with `python -m eval.run` and `python -m eval.run hybrid-hard hard_questions.json`.
