"""Run a private PostgreSQL server for this project: python scripts/localdb.py start|stop

It lives in .pgdata/, listens only on this computer, and leaves any other
PostgreSQL installation alone. A random password is written to .env.
"""
import os
import secrets
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / ".pgdata"
PORT = 5433
BIN = Path(os.environ.get("PG_BIN", r"C:\Program Files\PostgreSQL\18\bin"))


def run(tool, *args, **kwargs):
    return subprocess.run([str(BIN / tool), *args], **kwargs)


def create():
    password = secrets.token_urlsafe(24)
    with tempfile.TemporaryDirectory() as folder:
        pwfile = Path(folder) / "pw"
        pwfile.write_text(password)
        run("initdb", "-D", str(DATA), "-U", "campus", "-E", "UTF8", "--locale=C",
            "--auth=scram-sha-256", f"--pwfile={pwfile}", check=True)
    (ROOT / ".env").write_text(f"DATABASE_URL=postgresql://campus:{password}@127.0.0.1:{PORT}/postgres\n")


def main(action):
    if action == "start":
        if not DATA.exists():
            create()
        if run("pg_ctl", "-D", str(DATA), "status", capture_output=True).returncode == 0:
            print("database already running")
            return
        run("pg_ctl", "-D", str(DATA), "-l", str(ROOT / "postgres.log"),
            "-o", f"-p {PORT} -h 127.0.0.1", "-w", "start",
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print(f"database running on port {PORT}")
    elif action == "stop":
        run("pg_ctl", "-D", str(DATA), "stop", check=True)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "")
