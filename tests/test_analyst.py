from __future__ import annotations
from contextlib import closing
import json, sqlite3, tempfile, unittest
from pathlib import Path
import httpx
from fastapi.testclient import TestClient
from tennis_ai.config import Settings
from tennis_ai.data import TennisData, DataError, DEMO_END, create_demo, open_readonly
from tennis_ai.llm import LLMClient
from tennis_ai.main import create_app
from tennis_ai.retrieval import KnowledgeIndex
from tennis_ai.analyst import AnalystRun

DEFAULT={"p1":"demo-01","p2":"demo-02","surface":"Clay","as_of":"2026-08-16","question":"Who has the advantage and why?"}

def answer_message(content):
    return httpx.Response(200,json={"choices":[{"message":{"role":"assistant","content":content}}]})

class AnalystTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.settings=Settings(db_path=self.root/"demo.sqlite",index_path=self.root/"vectors.sqlite")
    def app(self,**kwargs):
        return TestClient(create_app(self.settings,**kwargs))
    def data(self):
        return TennisData(self.settings)
    def set(self,**kwargs):
        from dataclasses import replace
        self.settings=replace(self.settings,**kwargs)
    def test_demo_seed_reproducible(self):
        a=self.data()
        self.assertEqual(a.status()["matches"],480)
        self.assertEqual(a.status()["players"],8)
        self.assertTrue(a.status()["synthetic"])
        self.assertEqual(a.form("demo-01","Clay","2026-08-16"),self.data().form("demo-01","Clay","2026-08-16"))
    def test_demo_will_not_overwrite_existing_db(self):
        with closing(sqlite3.connect(self.settings.db_path)) as c:c.execute("CREATE TABLE user_data(x)")
        with self.assertRaises(DataError):create_demo(self.settings.db_path)
        with closing(sqlite3.connect(self.settings.db_path)) as c:self.assertIsNotNone(c.execute("SELECT name FROM sqlite_master WHERE name='user_data'").fetchone())
    def test_readonly_db(self):
        self.data()
        with closing(open_readonly(self.settings.db_path)) as c:
            with self.assertRaises(sqlite3.OperationalError):c.execute("DELETE FROM matches")
    def test_surface_elo_symmetry(self):
        d=self.data(); a=d.predict("demo-01","demo-02","Clay","2026-08-16");b=d.predict("demo-02","demo-01","Clay","2026-08-16")
        self.assertAlmostEqual(a["probability_p1"]+b["probability_p1"],1.0,places=4)
        self.assertEqual(a["method"],"Synthetic surface Elo baseline")
    def test_strict_as_of(self):
        d=self.data()
        rows=d.match_rows("2026-08-15")
        self.assertTrue(all(r["match_date"]<"2026-08-15" for r in rows))
        self.assertEqual(len(d.match_rows("2026-08-16"))-len(rows),2)
    def test_same_day_and_no_history(self):
        d=self.data()
        self.assertEqual(d.form("demo-01","Clay","2025-01-01")["total_matches"],0)
        with self.assertRaises(DataError):d.predict("demo-01","demo-02","Clay","2025-01-01")
    def test_h2h_symmetry_and_counts(self):
        d=self.data()
        a=d.h2h("demo-01","demo-02","Clay","2026-08-16");b=d.h2h("demo-02","demo-01","Clay","2026-08-16")
        self.assertEqual(a["overall"]["p1_wins"],b["overall"]["p2_wins"])
        self.assertEqual(a["overall"]["matches"],a["overall"]["p1_wins"]+a["overall"]["p2_wins"])
        self.assertLessEqual(a["on_surface"]["matches"],a["overall"]["matches"])
    def test_search_parameter_bound(self):
        d=self.data()
        self.assertEqual(d.players("%"),[])
        self.assertEqual(d.players("' OR 1=1 --"),[])
        self.assertEqual(len(d.players("Alex")),1)
    def test_retrieval_calibration(self):
        index=KnowledgeIndex(self.settings,LLMClient(self.settings))
        result=index.search("How does Brier score measure probability calibration?")
        self.assertEqual(result["hits"][0]["id"],"calibration")
        self.assertIn("TF-IDF",result["method"])
    def test_retrieval_surface(self):
        result=KnowledgeIndex(self.settings,LLMClient(self.settings)).search("surface win rate sample size hard clay grass")
        self.assertEqual(result["hits"][0]["id"],"surface")
    def test_retrieval_head_to_head(self):
        result=KnowledgeIndex(self.settings,LLMClient(self.settings)).search("head-to-head pair meetings")
        self.assertIn("h2h",[v["id"] for v in result["hits"]])
    def test_api_offline(self):
        with self.app() as client:
            self.assertEqual(client.get("/").status_code,200)
            self.assertEqual(client.get("/api/status").json()["matches"],480)
            self.assertEqual(len(client.get("/api/players").json()["players"]),8)
            r=client.post("/api/analyze",json=DEFAULT)
            self.assertEqual(r.status_code,200)
            d=r.json()
            self.assertEqual(d["analysis_mode"],"offline evidence summary")
            self.assertIn("fictional",d["answer"].lower());self.assertTrue(d["prediction"])
            self.assertTrue(set(d["citations"]).issubset({s["id"] for s in d["sources"]}))
    def test_head_to_head_query(self):
        with self.app() as c:
            d=c.post("/api/analyze",json={**DEFAULT,"question":"What is their head-to-head history?"}).json()
            self.assertIn("meetings",d["answer"])
            self.assertIn("E5",d["citations"])
    def test_followup_recomputes_evidence_for_new_surface(self):
        with self.app() as client:
            result=client.post("/api/analyze",json={**DEFAULT,
                "question":"What about grass?", "history":["What is their head-to-head record?"]}).json()
            self.assertEqual(result["surface"],"Grass")
            self.assertIn("meetings",result["answer"])
            self.assertEqual(result["head_to_head"]["surface"],"Grass")
            self.assertIn("on grass",result["answer"])
            last=result["head_to_head"]["last_on_surface"]
            if last:
                self.assertEqual(last["surface"],"Grass")
                self.assertIn(last["match_date"],result["answer"])
            else:
                self.assertIn("no recorded meetings",result["answer"])
            self.assertIn("E5",result["citations"])
            self.assertEqual(client.post("/api/analyze",json={**DEFAULT,"history":["Why?"]*9}).status_code,422)
    def test_chat_does_not_invent_live_news(self):
        with self.app() as client:
            result=client.post("/api/analyze",json={**DEFAULT,"question":"Any injury news?"}).json()
            self.assertIn("I can help",result["answer"])
            self.assertNotIn("favors",result["answer"])
    def test_tour_filters(self):
        with self.app() as client:
            self.assertEqual(len(client.get("/api/players?tour=ATP").json()["players"]),8)
            self.assertEqual(client.get("/api/players?tour=WTA&q=Alex").json()["players"],[])
            self.assertEqual(client.get("/api/players?tour=unknown").status_code,422)
    def test_conversation_topics(self):
        from tennis_ai.conversation import interpret
        for question, topic in [("When did they last meet?", "h2h"),
                                ("What are their Elo ratings?", "ratings"),
                                ("What is Elo?", "method"),
                                ("Who has a better win rate?", "form"),
                                ("Who has more momentum?", "form"),
                                ("Who is the frontrunner?", "prediction"),
                                ("Have they faced off?", "h2h"),
                                ("Any injury news lately?", "unsupported"),
                                ("Why?", "prediction")]:
            self.assertEqual(interpret(question, [], "Hard"), (topic,"Hard"))
    def test_followup_menu_avoids_recent_topics(self):
        from tennis_ai.local_chat import choices
        from tennis_ai.conversation import topic_for
        from types import SimpleNamespace
        run = SimpleNamespace(surface="Clay", topic="h2h", prediction=True,
                              history=["Who is favored?", "How confident is that?"])
        topics = {topic_for(q.casefold()) for q in choices(run)}
        self.assertEqual(topics, {"form", "ratings", "courts"})
    def test_followup_error_keeps_evidence(self):
        from unittest.mock import Mock
        with self.app() as c:
            c.app.state.local_chat = Mock()
            c.app.state.local_chat.followup.side_effect = RuntimeError("private")
            result = c.post("/api/analyze", json=DEFAULT).json()
            self.assertIn("fictional", result["answer"])
            self.assertIn("Local suggestions are unavailable", result["warnings"][-1])
            self.assertNotIn("private", str(result))
    def test_api_rejects_same_player_and_cross_field(self):
        with self.app() as c:
            for changes in ({"p2":"demo-01"},{"surface":"Carpet"},{"p2":"missing"},{"question":" "},{"as_of":"not-date"}):
                self.assertEqual(c.post("/api/analyze",json={**DEFAULT,**changes}).status_code,422)
    def test_api_unavailable_prediction_still_returns_evidence(self):
        with self.app() as c:
            d=c.post("/api/analyze",json={**DEFAULT,"as_of":"2025-01-01"}).json()
            self.assertIsNone(d["prediction"])
            self.assertIn("no demo prediction",d["answer"])
    def test_connected_predictor_uses_exact_api_contract(self):
        self.data()
        self.set(data_mode="connected")
        def handler(req):
            self.assertEqual(req.url.path,"/predict")
            self.assertEqual(req.url.params["p1"],"demo-01")
            self.assertEqual(req.url.params["surface"],"Clay")
            self.assertEqual(req.url.params["as_of"],"2026-08-16")
            return httpx.Response(200,json={"p1_win_probability":0.64,"confidence":"medium","warnings":["Limited clay history"],
                       "explanation":{"contributions":[{"label":"Recent form","delta":0.025}],"note":"Sensitivity only."}})
        with self.app(predictor_transport=httpx.MockTransport(handler)) as c:
            d=c.post("/api/analyze",json=DEFAULT).json()
            self.assertEqual(d["prediction"]["probability_p1"],0.64)
            self.assertEqual(d["prediction"]["factors"][0]["delta_pp"],2.5)
            self.assertEqual(d["prediction"]["method"],"Existing calibrated gradient-boosted classifier")
    def test_connected_failure_never_fake_demo_prediction(self):
        self.data();self.set(data_mode="connected")
        transport=httpx.MockTransport(lambda _:httpx.Response(503,json={"detail":"no model"}))
        # Mock predictor contract, actual demo fixture only used as the test database.
        with self.app(predictor_transport=transport) as c:
            d=c.post("/api/analyze",json=DEFAULT).json()
            self.assertIsNone(d["prediction"]);self.assertTrue(d["warnings"])
    def test_llm_tool_call_then_cited_answer(self):
        self.set(llm_enabled=True,llm_api_key="example-test-key")
        calls=[]
        def handler(req):
            body=json.loads(req.content);calls.append(body)
            self.assertEqual(req.headers["authorization"],"Bearer example-test-key")
            if len(calls)==1:
                self.assertEqual(req.url.path,"/v1/chat/completions")
                self.assertIn("tools",body)
                return httpx.Response(200,json={"choices":[{"message":{"role":"assistant","content":None,"tool_calls":[{"id":"call_1","type":"function","function":{"name":"player_form","arguments":'{"player":"p1"}'}}]}}]})
            self.assertEqual(body["messages"][-1]["role"],"tool")
            self.assertEqual(body["messages"][-1]["tool_call_id"],"call_1")
            return answer_message(json.dumps({"answer":"This is a fictional demo. [E1] The selected player's historical form is shown in the match record. [E3]","citations":["E1","E3"]}))
        with self.app(llm_transport=httpx.MockTransport(handler)) as c:
            d=c.post("/api/analyze",json=DEFAULT).json()
            self.assertEqual(d["analysis_mode"],"LLM + evidence")
            self.assertTrue(any(t["origin"]=="llm" and t["tool"]=="player_form" for t in d["tool_trace"]))
            self.assertEqual(len(calls),2)
    def test_llm_rejects_invented_citation(self):
        self.set(llm_enabled=True)
        mock=httpx.MockTransport(lambda _:answer_message(json.dumps({"answer":"Fictional demo. [E99]","citations":["E99"]})))
        with self.app(llm_transport=mock) as c:
            d=c.post("/api/analyze",json=DEFAULT).json()
            self.assertEqual(d["analysis_mode"],"offline fallback")
            self.assertNotIn("E99",d["answer"])
    def test_llm_rejects_unsupported_numeric_claim(self):
        self.set(llm_enabled=True)
        mock=httpx.MockTransport(lambda _:answer_message(json.dumps({"answer":"Fictional demo. Player won 983.7% of matches. [E3]","citations":["E3"]})))
        with self.app(llm_transport=mock) as c:
            d=c.post("/api/analyze",json=DEFAULT).json()
            self.assertEqual(d["analysis_mode"],"offline fallback")
            self.assertNotIn("983.7%",d["answer"])
    def test_provider_outage_falls_back(self):
        self.set(llm_enabled=True)
        with self.app(llm_transport=httpx.MockTransport(lambda _:httpx.Response(429))) as c:
            d=c.post("/api/analyze",json=DEFAULT).json()
            self.assertEqual(d["analysis_mode"],"offline fallback")
            self.assertTrue(any("429" in w for w in d["warnings"]))
    def test_agent_allowlist(self):
        d=self.data(); llm=LLMClient(self.settings); index=KnowledgeIndex(self.settings,llm)
        a=AnalystRun(d,index,llm,self.settings,"demo-01","demo-02","Clay","2026-08-16","Why?")
        with self.assertRaises(DataError):a.execute("run_sql",{"query":"DROP TABLE matches"})
        with self.assertRaises(DataError):a.execute("player_form",{"player":"other"})
        with self.assertRaises(DataError):a.execute("predict_match",{"p1":"invalid"})

    def test_desktop_provider_switch_and_tool_roundtrip(self):
        from unittest.mock import patch
        from desktop import connect_openai
        from tennis_ai.llm import LLMError

        def provider(req):
            self.assertEqual(req.url.host, "api.openai.com")
            body = json.loads(req.content)
            if req.url.path.endswith("/embeddings"):
                return httpx.Response(200, json={"data": [
                    {"index": i, "embedding": [1, 2, 3]} for i in range(len(body["input"]))
                ]})
            if "tools" not in body:
                return answer_message("OK")
            if body["messages"][-1]["role"] == "tool":
                return answer_message(json.dumps({"answer": "Fictional demo. [E1]", "citations": ["E1"]}))
            call = {"type": "function", "id": "call1",
                    "function": {"name": "data_status", "arguments": "{}"}}
            return httpx.Response(200, json={"choices": [{"message": {"tool_calls": [call]}}]})

        with self.app() as client:
            app = client.app
            with patch.object(LLMClient, "embeddings", side_effect=LLMError("offline")):
                with self.assertRaises(LLMError):
                    connect_openai(app, "dummy")
            self.assertFalse(client.get("/api/status").json()["llm_configured"])
            with patch("tennis_ai.llm.LLMClient", side_effect=lambda s: LLMClient(s, httpx.MockTransport(provider))):
                connect_openai(app, "dummy")
            status = client.get("/api/status")
            self.assertTrue(status.json()["llm_configured"])
            self.assertNotIn("dummy", status.text)
            result = client.post("/api/analyze", json=DEFAULT).json()
            self.assertEqual(result["analysis_mode"], "LLM + evidence")
            self.assertTrue(result["retrieval_methods"][0].startswith("Dense"))
            self.assertEqual(result["tool_trace"][-1]["origin"], "llm")

    def test_dense_embeddings_cache(self):
        self.set(llm_enabled=True,embedding_mode="api")
        batches=[]
        def handler(req):
            body=json.loads(req.content); batch=body["input"]; batches.append(len(batch))
            # Deterministic transport fixture, not real neural embeddings.
            return httpx.Response(200,json={"data":[{"index":i,"embedding":[1.0, float("calibration" in t.lower()),0.1]} for i,t in enumerate(batch)]})
        llm=LLMClient(self.settings,httpx.MockTransport(handler))
        a=KnowledgeIndex(self.settings,llm).search("calibration")
        b=KnowledgeIndex(self.settings,llm).search("calibration")
        self.assertIn("Dense API",a["method"])
        self.assertEqual(a["hits"],b["hits"])
        self.assertEqual(batches,[12,1,1])
    def test_dense_embedding_failure_fallback(self):
        self.set(llm_enabled=True,embedding_mode="api")
        llm=LLMClient(self.settings,httpx.MockTransport(lambda _:httpx.Response(503)))
        d=KnowledgeIndex(self.settings,llm).search("calibration")
        self.assertIn("TF-IDF",d["method"]);self.assertTrue(d["warning"])
    def test_tool_call_budget(self):
        self.set(llm_enabled=True,max_tool_calls=1)
        msg={"role":"assistant","content":None,"tool_calls":[{"id":str(i),"type":"function","function":{"name":"data_status","arguments":"{}"}} for i in range(2)]}
        with self.app(llm_transport=httpx.MockTransport(lambda _:httpx.Response(200,json={"choices":[{"message":msg}]}))) as c:
            d=c.post("/api/analyze",json=DEFAULT).json()
            self.assertEqual(d["analysis_mode"],"offline fallback")

if __name__=="__main__":unittest.main()
