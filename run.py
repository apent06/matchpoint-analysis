"""Start MatchPoint and tennis-ev with one database, one model and one port."""
import os
from pathlib import Path

from tennis_ai.config import load_dotenv

ROOT = Path(__file__).resolve().parent


def prepare():
    from datetime import date, timedelta
    from contextlib import closing
    from ingest.db import connect, init_db
    from ingest.loaders import generate_synthetic
    from model.elo import rebuild
    from model.train import train

    folder = ROOT / "data" / "demo"
    folder.mkdir(parents=True, exist_ok=True)
    database, model = folder / "matches.db", folder / "model.pkl"
    if not database.exists() or not model.exists():
        import tempfile
        with tempfile.TemporaryDirectory(dir=folder) as temp:
            db = Path(temp) / "matches.db"
            trained = Path(temp) / "model.pkl"
            print("Training on 1,800 synthetic matches. First run only.", flush=True)
            with closing(connect(str(db))) as conn:
                init_db(conn)
                generate_synthetic(conn, n_players=30, n_matches=1800)
                rebuild(conn)
                today = date.today()
                train(conn, (today-timedelta(days=1095)).isoformat(), today.isoformat(), str(trained))
            db.replace(database)
            trained.replace(model)
    return database, model


def build():
    load_dotenv(ROOT / ".env")
    mode = os.getenv("MATCHPOINT_DATA", "demo")
    if mode == "demo":
        database, model = prepare()
    elif mode == "local":
        database = Path(os.getenv("TENNIS_DB", "tennis.db")).resolve()
        model = Path(os.getenv("TENNIS_MODEL", "model.pkl")).resolve()
        if not database.is_file() or not model.is_file():
            raise SystemExit("Check TENNIS_DB and TENNIS_MODEL in .env. Both local files must exist.")
    else:
        raise SystemExit("Choose MATCHPOINT_DATA=demo or local.")
    os.environ.update(TENNIS_DB=str(database), TENNIS_MODEL=str(model),
                      TENNIS_DB_PATH=str(database), TENNIS_MODE="connected",
                      TENNIS_PREDICTOR_URL="internal")
    from api import main as predictor
    from tennis_ai.main import create_app
    predictor.DB_PATH, predictor.MODEL_PATH = str(database), str(model)
    predictor._model_cache = None
    predictor.model()
    analyst = create_app()
    @analyst.get("/predictor", include_in_schema=False)
    def original_view():
        page = predictor.index().body.decode("utf-8")
        status = analyst.state.data.status()
        if status["reference_date"]:
            page = page.replace("<body>", f'<body data-reference="{status["reference_date"]}" data-latest="{status["latest_match"]}">')
        if analyst.state.data.synthetic:
            page = page.replace("← MatchPoint Analysis", "← MatchPoint Analysis · Synthetic matches")
        return predictor.HTMLResponse(page)
    analyst.mount("/", predictor.app)
    return analyst


if __name__ == "__main__":
    import uvicorn
    os.chdir(ROOT)
    os.environ.setdefault("OMP_NUM_THREADS", "2")
    uvicorn.run(build(), host=os.getenv("MATCHPOINT_HOST", "127.0.0.1"), port=8001)
