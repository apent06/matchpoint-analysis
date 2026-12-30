"""Reproducible offline retrieval and grounded-summary smoke evaluation.

Run: python -m tennis_ai.evaluate
Optional --json writes the actual measurement. This is a small hand-labeled
methodology test (not an evaluation of live LLM performance).
"""
from __future__ import annotations
import argparse,json,tempfile
from pathlib import Path
from .config import Settings
from .data import TennisData
from .llm import LLMClient
from .retrieval import KnowledgeIndex
from .analyst import AnalystRun

QUERIES=[
 ("How is data leakage prevented?", "point_in_time"),
 ("What does the Brier score measure?", "calibration"),
 ("What features does gradient boosting use?", "model"),
 ("How are contribution values calculated?", "sensitivity"),
 ("How do stale or missing records affect confidence?", "freshness"),
 ("What does clay surface win rate mean?", "surface"),
 ("What is recent form and season record?", "form"),
 ("How is head-to-head history counted?", "h2h"),
 ("Did the model beat closing odds in the saved evaluation?", "results"),
 ("Are these fictional synthetic demo players?", "demo"),
 ("How does the Elo baseline work?", "elo"),
 ("How are retrieved documents used for grounding?", "retrieval"),
]
def evaluate():
    with tempfile.TemporaryDirectory() as tmp:
        settings=Settings(db_path=Path(tmp)/"demo.sqlite",index_path=Path(tmp)/"index.sqlite")
        llm=LLMClient(settings); index=KnowledgeIndex(settings,llm); data=TennisData(settings)
        rows=[]
        for question,expected in QUERIES:
            hits=index.search(question)["hits"]
            ids=[h["id"] for h in hits]
            rank=ids.index(expected)+1 if expected in ids else None
            rows.append({"question":question,"expected":expected,"top3":ids,"rank":rank})
        queries=["Who has the advantage and why?","Compare their recent form and surface records.",
                 "What is their head-to-head record?","How is data leakage prevented?"]
        summaries=[]
        for q in queries:
            r=AnalystRun(data,index,llm,settings,"demo-01","demo-02","Clay","2026-08-16",q).run()
            good=set(r["citations"]).issubset({s["id"] for s in r["sources"]}) and bool(r["citations"])
            summaries.append({"question":q,"has_valid_source_ids":good,"explicit_synthetic_label":"fictional" in r["answer"].lower(),"analysis_mode":r["analysis_mode"]})
        return {"evaluation":"Small hand-labeled local TF-IDF retrieval and offline summary checks",
                "query_count":len(rows),"recall_at_3":sum(bool(x["rank"]) for x in rows)/len(rows),
                "top_1_accuracy":sum(x["rank"]==1 for x in rows)/len(rows),
                "mrr_at_3":sum(1/x["rank"] if x["rank"] else 0 for x in rows)/len(rows),
                "cases":rows,"offline_summaries":summaries,"limits":"Not a live LLM, semantic factuality, real-match accuracy, production or investment evaluation."}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--json",type=Path);a=p.parse_args();r=evaluate()
    print(json.dumps(r,indent=2))
    if a.json:a.json.write_text(json.dumps(r,indent=2)+"\n")
