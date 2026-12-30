"""Interactive local setup. Credentials stay in the current Python process."""
from contextlib import closing
from datetime import date, timedelta
from getpass import getpass
import os
from pathlib import Path
import sqlite3
import tempfile
import threading
import webbrowser

from run import ROOT, build
from tennis_ai.config import load_dotenv


def rebuild_local(source):
    """Create an isolated working copy and train without editing the input."""
    from ingest.db import connect, init_db
    from ingest.loaders import load_tennis_data_file
    from model.elo import rebuild
    from model.train import train

    folder = ROOT / "data" / "history"
    folder.mkdir(parents=True, exist_ok=True)
    dest = Path(tempfile.mkdtemp(dir=folder))
    db = dest / "tennis.db"
    model = dest / "model.pkl"
    if source.is_file():
        with closing(sqlite3.connect(source.resolve().as_uri()+"?mode=ro",uri=True)) as original:
            with closing(sqlite3.connect(db)) as copy:
                original.backup(copy)
    elif not source.is_dir():
        raise ValueError("Select a SQLite file or a folder of season spreadsheets.")
    with closing(connect(str(db))) as conn:
        init_db(conn)
        if source.is_dir():
            files = sorted(f for f in source.iterdir() if f.suffix.lower() in {".xlsx",".csv"} and not f.name.startswith("~"))
            if not files:
                raise ValueError("No .xlsx or .csv files found.")
            for file in files:
                tour = "WTA" if file.name.lower().startswith("w") else "ATP"
                counts = load_tennis_data_file(conn, str(file), tour)
                print(file.name, tour, counts["inserted"], "matches")
                if not counts["seen"]:
                    raise ValueError(f"No usable records in {file.name}.")
        n, first, last = conn.execute("SELECT count(*),min(match_date),max(match_date) FROM matches").fetchone()
        if not n:
            raise ValueError("No matches available.")
        if conn.execute("SELECT 1 FROM matches WHERE lower(source) LIKE 'synthetic%' LIMIT 1").fetchone():
            raise ValueError("Synthetic records detected. Choose a historical database.")
        print(f"Training on history from {first} through {last} ({n} records).")
        rebuild(conn)
        train(conn, first, (date.fromisoformat(last)+timedelta(days=1)).isoformat(), str(model))
    return db, model


def save_paths(db, model):
    target = ROOT / ".env"
    keys = {"MATCHPOINT_DATA":"local", "TENNIS_DB":db.relative_to(ROOT).as_posix(),
            "TENNIS_MODEL":model.relative_to(ROOT).as_posix()}
    lines = target.read_text(encoding="utf-8").splitlines() if target.exists() else []
    lines = [line for line in lines if line.partition("=")[0].strip() not in keys]
    lines.extend(f"{k}={v}" for k,v in keys.items())
    tmp = ROOT / "data" / "history" / ".env.tmp"
    tmp.write_text("\n".join(lines)+"\n", encoding="utf-8")
    tmp.replace(target)
    os.environ.update(keys)


def main():
    os.chdir(ROOT)
    os.environ.setdefault("OMP_NUM_THREADS","2")
    load_dotenv()
    path = input("Drag tennis.db or a season folder here, type DOWNLOAD for 2022-26 Tennis-Data, or press Enter to reuse current settings: ").strip().strip('"')
    if path:
        if path.upper() == "DOWNLOAD":
            from seasons import download
            with tempfile.TemporaryDirectory() as folder:
                download(Path(folder))
                db, model = rebuild_local(Path(folder))
        else:
            db, model = rebuild_local(Path(path).expanduser())
        save_paths(db, model)
        print("Saved local file paths. Your source data is unchanged.")
    enable = input("Send match evidence to OpenAI for chat and embeddings? Usage charges may apply. [y/N] ")
    if enable.lower().strip() in {"y","yes"}:
        key = os.getenv("OPENAI_API_KEY") or getpass("OpenAI API key (hidden, session only): ").strip()
        if not key:
            raise SystemExit("No key provided. Run again and choose offline mode.")
        os.environ.update(LLM_API_KEY=key, LLM_ENABLED="true", EMBEDDING_MODE="api",
                          LLM_BASE_URL="https://api.openai.com/v1")
    else:
        os.environ.update(LLM_ENABLED="false", EMBEDDING_MODE="local")
    import uvicorn
    app = build()
    threading.Timer(2, webbrowser.open, args=("http://127.0.0.1:8001",)).start()
    uvicorn.run(app, host="127.0.0.1", port=8001)


if __name__ == "__main__":
    main()
