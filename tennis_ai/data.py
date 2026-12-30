"""Read-only historical stats and the existing predictor's probability endpoint."""
from __future__ import annotations
from datetime import date, timedelta
from contextlib import closing
from pathlib import Path
import math
import random
import sqlite3
from typing import Any
import httpx
from .config import Settings

SURFACES = ("Hard", "Clay", "Grass")
DEMO_PLAYERS = [
    ("demo-01","Alex Morgan", "ATP", 1650, (70,-50,10)),
    ("demo-02","Jordan Reyes","ATP", 1600, (-20,100,-40)),
    ("demo-03","Samira Vale","ATP", 1550, (40,20,-10)),
    ("demo-04","Riley Chen","ATP", 1510, (-30,60,80)),
    ("demo-05","Taylor Brooks","ATP", 1500, (10,-40,65)),
    ("demo-06","Casey Kim","ATP", 1480, (60,-10,-40)),
    ("demo-07","Jamie Patel","ATP", 1440, (0,30,-20)),
    ("demo-08","Rowan Stone","ATP", 1410, (-20,20,50)),
]
# All players and match records in this fixture are fictional.
DEMO_END = date(2026, 8, 15)
DEMO_SCHEMA = """
CREATE TABLE players(player_id TEXT PRIMARY KEY, full_name TEXT NOT NULL, tour TEXT);
CREATE TABLE matches(match_key TEXT PRIMARY KEY, source TEXT NOT NULL, match_date TEXT NOT NULL,
tour TEXT, tournament TEXT, surface TEXT, winner_id TEXT, loser_id TEXT);
CREATE INDEX idx_demo_w ON matches(winner_id, match_date);
CREATE INDEX idx_demo_l ON matches(loser_id, match_date);
CREATE TABLE demo_meta(version TEXT NOT NULL);
"""

class DataError(Exception):
    """Safe, user-visible input/data error."""

def create_demo(path: Path) -> None:
    """Create a reproducible synthetic fixture, never overwrite existing data."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        with closing(sqlite3.connect(path)) as conn:
            try:
                version = conn.execute("SELECT version FROM demo_meta").fetchone()
            except sqlite3.Error as exc:
                raise DataError("Demo path exists but is not a Tennis AI demo database. Use a new path.") from exc
            if version != ("v1",):
                raise DataError("Demo database version unknown. Use a new path.")
        return
    rng = random.Random(42)
    start = DEMO_END - timedelta(days=239)
    with closing(sqlite3.connect(path)) as conn:
        conn.executescript(DEMO_SCHEMA)
        conn.executemany("INSERT INTO players VALUES (?,?,?)",[(p[0],p[1],p[2]) for p in DEMO_PLAYERS])
        records = []
        for i in range(480):
            day = start + timedelta(days=i//2)
            a,b = rng.sample(DEMO_PLAYERS,2)
            s = rng.choices(SURFACES, (0.49,0.35,0.16))[0]
            si = SURFACES.index(s)
            probability = 1/(1+10**((b[3]+b[4][si]-a[3]-a[4][si])/400))
            w,l = (a,b) if rng.random() < probability else (b,a)
            records.append((f"synthetic-{i+1:04}","synthetic-demo",day.isoformat(),"ATP",
                            "Fictional Tour Event",s,w[0],l[0]))
        conn.executemany("INSERT INTO matches VALUES (?,?,?,?,?,?,?,?)",records)
        conn.execute("INSERT INTO demo_meta VALUES ('v1')")
        conn.commit()

def open_readonly(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(path.resolve().as_uri()+"?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only=ON")
    return conn

def percent(wins: int, n: int) -> float | None:
    return round(100*wins/n, 1) if n else None

class TennisData:
    def __init__(self, settings: Settings, transport: httpx.BaseTransport | None = None):
        self.settings = settings
        self.transport = transport
        if settings.data_mode == "demo":
            create_demo(settings.db_path)
        with closing(open_readonly(settings.db_path)) as conn:
            conn.execute("SELECT player_id, full_name, tour FROM players LIMIT 1")
            conn.execute("SELECT match_key,source,match_date,surface,winner_id,loser_id FROM matches LIMIT 1")
            sources=[str(r[0]).lower() for r in conn.execute("SELECT DISTINCT source FROM matches")]
            synthetic=[s for s in sources if s.startswith("synthetic")]
            if synthetic and len(synthetic)!=len(sources):
                raise DataError("Mixed synthetic and historical matches detected. Use a separate database for each dataset.")
            self.synthetic=settings.data_mode=="demo" or bool(synthetic)

    def players(self, query: str="",limit: int=30,tour: str|None=None) -> list[dict]:
        query = query.strip()
        # Escape SQL LIKE metacharacters; all user input is bound, not interpolated.
        like = "%" + query.replace("\\","\\\\").replace("%","\\%").replace("_","\\_") + "%"
        with closing(open_readonly(self.settings.db_path)) as conn:
            if not query and not self.synthetic:
                # Rank within each tour so an unfiltered list includes both tours.
                rows = conn.execute("""
                    WITH appearances AS (
                        SELECT winner_id AS pid FROM matches
                        UNION ALL SELECT loser_id FROM matches
                    ), ranked AS (
                        SELECT player_id AS id, full_name AS name, tour,
                               ROW_NUMBER() OVER (PARTITION BY tour ORDER BY COUNT(*) DESC, player_id) AS pos
                        FROM players JOIN appearances ON pid = player_id
                        WHERE (? IS NULL OR tour = ?)
                        GROUP BY player_id
                    )
                    SELECT id, name, tour FROM ranked ORDER BY (pos-1)/2, tour, pos LIMIT ?
                """, (tour,tour,min(max(limit, 1), 100))).fetchall()
                return [dict(r) for r in rows]
            rows = conn.execute("""
                SELECT player_id AS id, full_name AS name, tour
                FROM players WHERE (full_name LIKE ? ESCAPE '\\' OR player_id = ?)
                AND (? IS NULL OR tour = ?)
                ORDER BY full_name, player_id LIMIT ?
            """,(like,query,tour,tour,min(max(limit,1),100))).fetchall()
        return [dict(r) for r in rows]

    def player(self, pid: str) -> dict:
        with closing(open_readonly(self.settings.db_path)) as conn:
            row=conn.execute("SELECT player_id AS id, full_name AS name, tour FROM players WHERE player_id=?",(pid,)).fetchone()
        if row is None:
            raise DataError("Player not found. Choose a player from the search results.")
        return dict(row)

    def status(self) -> dict:
        with closing(open_readonly(self.settings.db_path)) as conn:
            n, first, latest = conn.execute("SELECT COUNT(DISTINCT match_key), MIN(match_date), MAX(match_date) FROM matches").fetchone()
            players = conn.execute("SELECT COUNT(*) FROM players").fetchone()[0]
            tours = [r[0] for r in conn.execute("SELECT DISTINCT tour FROM players WHERE tour IN ('ATP','WTA') ORDER BY tour")]
        reference = (date.fromisoformat(latest)+timedelta(days=1)).isoformat() if latest else None
        if reference and self.settings.data_mode == "connected":
            reference = min(reference, date.today().isoformat())
        return {"data_mode":self.settings.data_mode,"synthetic":self.synthetic,
                "tours":tours,"earliest_match":first,"today":date.today().isoformat(),
                "matches":n,"players":players,"latest_match":latest,"reference_date":reference,
                "predictor": "Synthetic surface Elo baseline (not the trained tennis-ev model)" if self.settings.data_mode=="demo"
                else "Existing tennis-ev /predict API"}

    def match_rows(self, as_of: str, pid: str | None=None) -> list[dict]:
        # Deduplicate cross-provider rows by stable match_key. Exclude the as-of day.
        clause = "AND (winner_id=? OR loser_id=?)" if pid else ""
        params: tuple = (as_of,pid,pid) if pid else (as_of,)
        with closing(open_readonly(self.settings.db_path)) as conn:
            rows=conn.execute(f"""
                WITH canonical AS (
                  SELECT match_key, source, match_date, surface, winner_id, loser_id,
                         ROW_NUMBER() OVER(PARTITION BY match_key ORDER BY source) AS rn
                  FROM matches
                  WHERE match_date < ? {clause}
                    AND winner_id IS NOT NULL AND loser_id IS NOT NULL
                )
                SELECT match_key, match_date, surface, winner_id, loser_id
                FROM canonical WHERE rn=1 ORDER BY match_date, match_key
            """,params).fetchall()
        return [dict(r) for r in rows]

    def form(self, pid: str, surface: str, as_of: str) -> dict:
        p = self.player(pid)
        rows = self.match_rows(as_of,pid)
        recent = rows[-10:]
        ytd = [r for r in rows if r["match_date"] >= as_of[:4]+"-01-01"]
        surf = [r for r in rows if r["surface"] == surface]
        def record(rows):
            w=sum(r["winner_id"]==pid for r in rows)
            return {"wins":w,"losses":len(rows)-w,"matches":len(rows),"win_rate_pct":percent(w,len(rows))}
        return {"player":p,"as_of":as_of,"recent_results":[{"date":r["match_date"],"surface":r["surface"],
                "outcome":"W" if r["winner_id"]==pid else "L"} for r in recent],
                "last_10":record(recent),"season":record(ytd),"surface":surface,
                "surface_history":record(surf),"total_matches":len(rows),
                "latest_match":rows[-1]["match_date"] if rows else None,
                "days_since_match":(date.fromisoformat(as_of)-date.fromisoformat(rows[-1]["match_date"])).days if rows else None}

    def h2h(self, p1: str, p2: str, surface: str, as_of: str) -> dict:
        ids={p1,p2}
        rows=[r for r in self.match_rows(as_of,p1) if {r["winner_id"],r["loser_id"]}==ids]
        surface_rows=[r for r in rows if r["surface"]==surface]
        def record(rows):
            w = sum(r["winner_id"]==p1 for r in rows)
            return {"p1_wins":w,"p2_wins":len(rows)-w,"matches":len(rows)}
        return {"overall":record(rows),"surface":surface,"on_surface":record(surface_rows),"as_of":as_of,
                "last_meeting":rows[-1] if rows else None,
                "last_on_surface":surface_rows[-1] if surface_rows else None}

    def predict(self, p1: str, p2: str, surface: str, as_of: str) -> dict:
        if self.settings.data_mode == "demo":
            return self._demo_predict(p1,p2,surface,as_of)
        # Only contact the configured predictor. No arbitrary URLs/SQL from LLM.
        try:
            if self.settings.predictor_url == "internal":
                from api.main import _predict_core
                from fastapi import HTTPException
                try:
                    v = _predict_core(p1, p2, surface=surface, as_of=as_of).model_dump()
                except HTTPException as exc:
                    raise DataError(f"Predictor declined the matchup (HTTP {exc.status_code}). Check player history.") from exc
            else:
                with httpx.Client(timeout=self.settings.timeout_seconds,transport=self.transport,trust_env=False) as client:
                    resp=client.get(self.settings.predictor_url+"/predict",params={"p1":p1,"p2":p2,"surface":surface,"as_of":as_of})
                    resp.raise_for_status()
                    v=resp.json()
            probability=float(v["p1_win_probability"])
            if not math.isfinite(probability) or not 0 <= probability <= 1:
                raise ValueError("invalid probability")
            raw_explanation=v.get("explanation") or {}
            factors=[]
            for item in raw_explanation.get("contributions",[])[:6]:
                delta=float(item["delta"])
                if math.isfinite(delta):
                    factors.append({"label":str(item.get("label","Feature"))[:100],
                                    "delta_pp":round(100*delta,2),"favours":1 if delta>0 else 2})
            return {"probability_p1":round(probability,4),"probability_p2":round(1-probability,4),
                    "method":"Existing calibrated gradient-boosted classifier",
                    "ratings":{k:v["freshness"][k] for k in ("p1_rank","p2_rank","p1_elo","p2_elo","p1_elo_surface","p2_elo_surface")
                               if (v.get("freshness") or {}).get(k) is not None},
                    "confidence":str(v.get("confidence","unknown")),
                    "warnings":[str(w)[:300] for w in v.get("warnings",[])[:8]],
                    "factors":factors,"as_of":as_of,
                    "explanation_note":str(raw_explanation.get("note","Model sensitivity is not a causal explanation."))[:450]}
        except httpx.HTTPStatusError as exc:
            raise DataError(f"Existing predictor declined the request (HTTP {exc.response.status_code}). Check the selected players, history, and trained model.") from exc
        except (httpx.HTTPError,KeyError,ValueError,TypeError,AttributeError) as exc:
            raise DataError("Existing predictor unavailable or returned an invalid response. Verify it is running with the matching database and model.") from exc

    def _demo_predict(self,p1,p2,surface,as_of):
        rows=self.match_rows(as_of)
        ratings={}; counts={}
        def expected(a,b): return 1/(1+10**((b-a)/400))
        for r in rows:
            if r["surface"] != surface: continue
            a,b = r["winner_id"],r["loser_id"]
            ea,eb = ratings.get(a,1500.0),ratings.get(b,1500.0)
            adjust=24*(1-expected(ea,eb))
            ratings[a],ratings[b]=ea+adjust,eb-adjust
            counts[a]=counts.get(a,0)+1; counts[b]=counts.get(b,0)+1
        if not counts.get(p1) or not counts.get(p2):
            raise DataError("No pre-date surface history for at least one player; no demo prediction is available.")
        p=round(expected(ratings[p1],ratings[p2]),4)
        return {"probability_p1":p,"probability_p2":round(1-p,4),
                "method":"Synthetic surface Elo baseline","confidence":"demo only",
                "warnings":["Fictional match records; this is not an ATP/WTA forecast.",
                            "This baseline is not the original trained classifier."],
                "factors":[],"as_of":as_of,
                "explanation_note":f"Calculated from pre-date surface Elo ratings of {ratings[p1]:.0f} and {ratings[p2]:.0f}. No causal attribution."}
