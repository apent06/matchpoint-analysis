"""Build only a fictional, offline snapshot for GitHub Pages. Never load .env."""
import json
import shutil
import tempfile
from itertools import permutations
from pathlib import Path

from tennis_ai.analyst import AnalystRun
from tennis_ai.config import Settings
from tennis_ai.data import TennisData, SURFACES
from tennis_ai.llm import LLMClient
from tennis_ai.retrieval import KnowledgeIndex

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "tennis_ai" / "static"


def snapshot(temp):
    settings = Settings(db_path=temp / "fixture.db", index_path=temp / "vectors.db")
    data = TennisData(settings)
    status = data.status()
    players = sorted(data.players(), key=lambda p: p["id"])
    if not status["synthetic"] or status["matches"] != 480 or len(players) != 8:
        raise ValueError("Expected the isolated fictional match fixture")
    llm = LLMClient(settings)
    index = KnowledgeIndex(settings, llm)
    cases = {}
    for first, second in permutations(players, 2):
        for surface in SURFACES:
            analyst = AnalystRun(data, index, llm, settings, first["id"], second["id"],
                                 surface, status["reference_date"], "Compare all surfaces")
            result = analyst.run()
            if not result["synthetic"] or not result["prediction"]:
                raise ValueError("Missing synthetic forecast")
            responses = {"courts": result["answer"]}
            for topic, prompt in [
                ("prediction", "Who is favored and why?"), ("form", "Recent form this season"),
                ("five", "Last five matches"), ("h2h", "Head to head"),
                ("surfaceHistory", f"Head to head on {surface}"), ("status", "Data source"),
                ("confidence", "How confident?"), ("unsupported", "Help")
            ]:
                analyst.topic = {"five": "form", "surfaceHistory": "h2h"}.get(topic, topic)
                analyst.question = prompt
                responses[topic] = analyst.offline()["answer"]
            responses["method"] = ("This demo starts everyone at 1500 Elo on each surface. "
                                   "After a match, the winner gains points and the loser gives up the same amount. "
                                   "Upsets move the ratings further. The two court ratings determine the forecast. [E2]")
            result["sources"] = [s for s in result["sources"] if s["kind"] != "knowledge"]
            for source in result["sources"]:
                source["data"] = {}
                if source["kind"] == "prediction":
                    source["text"] += " Each surface starts at 1500 Elo with a K-factor of 24."
            # The header, each chat turn and the footer already identify the demo.
            notice = "This matchup uses fictional players and synthetic results. [E1]\n\n"
            result["responses"] = {k: v.removeprefix(notice) for k, v in responses.items()}
            cases["/".join((first["id"], second["id"], surface))] = result
    return {"status": status, "players": players, "cases": cases}


def build(output):
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        raise ValueError("Use an empty publication folder")
    with tempfile.TemporaryDirectory() as tmp:
        data = snapshot(Path(tmp))
    page = (STATIC / "index.html").read_text(encoding="utf-8")
    page = page.replace("/static/", "./").replace(
        '<script defer src="./app.js', '<script defer src="./fixture.js"></script>\n'
        '<script defer src="./demo.js"></script>\n<script defer src="./app.js')
    page = page.replace('<a href="/predictor">Predictor</a><a href="/docs" target="_blank" rel="noopener">API docs ↗</a>',
                        '<a href="https://github.com/apent06/matchpoint-analysis">View project ↗</a>')
    page = page.replace('type="date" required', 'type="date" required readonly')
    page = page.replace("Uses earlier matches only. The trained model stays fixed.", "Fixed date for this fictional season.")
    page = page.replace("Changing players or the reference date", "Changing players")
    page = page.replace("How does the model handle calibration and data leakage?", "How does surface Elo work?")
    page = page.replace("Historical data and probabilistic estimates only. Predictions are not guarantees.",
                        "Fictional matches · Surface Elo demo · Questions stay in your browser")
    page = page.replace("Evidence &amp; tool trace", "Evidence").replace('class="trace"', 'class="trace" hidden')
    page = page.replace('id="retrieval-method"', 'id="retrieval-method" hidden')
    page = page.replace("<head>", """<head>
<meta http-equiv="Content-Security-Policy" content="default-src 'self'; connect-src 'none'; form-action 'none'; base-uri 'none'; object-src 'none'">""")
    (output / "index.html").write_text(page, encoding="utf-8")
    for name in ("ball.svg", "style.css", "app.js"):
        shutil.copyfile(STATIC / name, output / name)
    shutil.copyfile(ROOT / "demo/demo.js", output / "demo.js")
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    (output / "fixture.js").write_text("const fixture = " + payload + ";\n", encoding="utf-8")


if __name__ == "__main__":
    import sys
    build(Path(sys.argv[1]))
