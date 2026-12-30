import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from run import build


class IntegrationTests(unittest.TestCase):
    def test_dashboard_and_predictor_agree(self):
        with patch.dict(os.environ, {"MATCHPOINT_DATA":"demo", "LLM_ENABLED":"false",
                                     "EMBEDDING_MODE":"local"}):
            with TestClient(build()) as client:
                for route in ["/", "/predictor", "/static/app.js", "/health"]:
                    self.assertEqual(client.get(route).status_code, 200, route)
                status = client.get("/api/status").json()
                self.assertTrue(status["synthetic"])
                players = client.get("/api/players").json()["players"]
                params = dict(p1=players[0]["id"], p2=players[1]["id"],
                              as_of=status["reference_date"], surface="Clay")
                summary = client.post("/api/analyze", json={
                    **params, "question":"Compare all surfaces"
                }).json()
                self.assertIn("fictional", summary["answer"])
                for row in summary["court_comparison"]["courts"]:
                    raw = client.get("/predict", params={**params, "surface":row["court"]})
                    self.assertEqual(raw.status_code, 200)
                    self.assertEqual(row["p1"], raw.json()["p1_win_probability"])
