from unittest import TestCase
from unittest.mock import Mock
from tempfile import TemporaryDirectory
from pathlib import Path
from fastapi.testclient import TestClient
from tennis_ai.main import create_app
from tennis_ai.config import Settings
from tennis_ai.scouting import compare_courts, court_summary
from tennis_ai.data import DataError


class ScoutingTests(TestCase):
    def test_surface_switch(self):
        data = Mock()
        data.predict.side_effect = [
            {"probability_p1": x, "warnings": [], "confidence": "high"}
            for x in [.7, .45, .5]
        ]
        result = compare_courts(data, "a", "b", "2026-04-01")
        self.assertTrue(result["favorite_changes"])
        self.assertEqual(result["spread_pp"], 25)
        self.assertIn("Grass: even", court_summary(result, "Lee", "Diaz"))

    def test_missing_surfaces(self):
        data = Mock()
        data.predict.side_effect = DataError("No history")
        result = compare_courts(data, "a", "b", "2026-04-01")
        self.assertIsNone(result["spread_pp"])
        self.assertFalse(result["favorite_changes"])
        self.assertTrue(all(r["p1"] is None for r in result["courts"]))

    def test_api_comparison(self):
        with TemporaryDirectory() as tmp:
            cfg = Settings(db_path=Path(tmp)/"demo.sqlite", index_path=Path(tmp)/"index.sqlite")
            with TestClient(create_app(cfg)) as client:
                result = client.post("/api/analyze",json={
                    "p1":"demo-01","p2":"demo-02","surface":"Clay",
                    "question":"Does the favorite change across hard, clay and grass?"
                }).json()
            courts = result["court_comparison"]["courts"]
            self.assertEqual(len(courts),3)
            self.assertEqual(courts[1]["p1"], result["prediction"]["probability_p1"])
            self.assertTrue(any(s["kind"]=="courts" and s["id"] in result["citations"] for s in result["sources"]))
            for stats in result["form"].values():
                recent = stats["recent_results"]
                self.assertEqual(len(recent),10)
                self.assertEqual(sum(r["outcome"]=="W" for r in recent),stats["last_10"]["wins"])
                self.assertTrue(all(r["date"]<result["as_of"] for r in recent))
