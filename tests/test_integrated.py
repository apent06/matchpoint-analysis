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
                self.assertIn("MatchPoint Analysis",client.get("/").text)
                self.assertIn("Synthetic matches",client.get("/predictor").text)
                self.assertEqual(client.get("/predict",params={**params,"as_of":"bad-date"}).status_code,422)
                self.assertEqual(client.get("/edge",params={**params,"odds_p1":0,"odds_p2":2}).status_code,422)
                for row in summary["court_comparison"]["courts"]:
                    raw = client.get("/predict", params={**params, "surface":row["court"]})
                    self.assertEqual(raw.status_code, 200)
                    self.assertEqual(row["p1"], raw.json()["p1_win_probability"])
                    swapped = client.get("/predict", params={**params,"surface":row["court"],
                                         "p1":params["p2"],"p2":params["p1"]}).json()
                    self.assertAlmostEqual(row["p1"]+swapped["p1_win_probability"], 1, places=4)
                    self.assertEqual(raw.json()["explanation"]["probability"], row["p1"])
