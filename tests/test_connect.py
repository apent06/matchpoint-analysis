from contextlib import closing
import csv
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import connect


class ImportTests(unittest.TestCase):
    def test_initials_and_wta_tiers_are_preserved_on_reload(self):
        from ingest.db import connect as open_db, init_db
        from ingest.loaders import load_tennis_data_file
        with tempfile.TemporaryDirectory() as folder, closing(open_db(":memory:")) as conn:
            init_db(conn)
            source = Path(folder) / "w2026.csv"
            source.write_text(
                "Date,Winner,Loser,Tournament,Tier,PSW,PSL\n"
                "2026-11-01,Lee A.,Lee B.,Open,WTA1000,1.5,2.8\n"
                "2026-11-01,Lee A.,Lee C.,Open,WTA1000,1.8,2.1\n"
            )
            for count in (2, 0):
                result = load_tennis_data_file(conn, str(source), "WTA")
                self.assertEqual(result["inserted"], count)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM players").fetchone()[0], 3)
            self.assertEqual(conn.execute(
                "SELECT COUNT(*) FROM matches JOIN closing_odds USING(match_key) "
                "WHERE winner_id != loser_id AND tour_level='M'"
            ).fetchone()[0], 2)

    def test_import_and_reuse_copy(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ):
            base = Path(folder)
            with patch.object(connect, "ROOT", base):
                import run
                _, _ = run.prepare()
                with closing(sqlite3.connect(run.ROOT / "data/demo/matches.db")) as demo:
                    rows = demo.execute("SELECT match_date, winner_name, loser_name, tournament, surface FROM matches").fetchall()
                seasons = base / "fixtures"
                seasons.mkdir()
                with (seasons / "2025.csv").open("w", newline="") as f:
                    writer = csv.writer(f)
                    writer.writerow(["Date","Winner","Loser","Tournament","Surface"])
                    writer.writerows(rows)
                db, model = connect.rebuild_local(seasons)
                self.assertTrue(model.is_file())
                before = db.read_bytes()
                clone, trained = connect.rebuild_local(db)
                self.assertEqual(before, db.read_bytes())
                self.assertNotEqual(db, clone)
                self.assertTrue(trained.is_file())
                (base / ".env").write_text("LLM_ENABLED=false\n")
                connect.save_paths(clone, trained)
                self.assertIn("MATCHPOINT_DATA=local", (base / ".env").read_text())
