"""FastAPI application. Start with: python -m uvicorn tennis_ai.main:app --port 8001"""
from __future__ import annotations
from datetime import date
from pathlib import Path
from typing import Annotated, Literal
from contextlib import asynccontextmanager
import httpx
from fastapi import FastAPI, HTTPException, Query
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from .config import Settings
from .data import TennisData, DataError
from .retrieval import KnowledgeIndex
from .llm import LLMClient
from .analyst import AnalystRun
from .local_chat import load_local

class AnalyzeRequest(BaseModel):
    p1: str=Field(min_length=1,max_length=120)
    p2: str=Field(min_length=1,max_length=120)
    surface: Literal["Hard","Clay","Grass"]="Hard"
    as_of: date|None=None
    question: str=Field(min_length=2,max_length=750)
    history: list[Annotated[str,Field(min_length=2,max_length=750)]]=Field(default_factory=list,max_length=8)

def create_app(settings:Settings|None=None,*,llm_transport:httpx.BaseTransport|None=None,predictor_transport:httpx.BaseTransport|None=None)->FastAPI:
    settings=settings or Settings.from_env()
    @asynccontextmanager
    async def lifespan(app:FastAPI):
        settings.validate()
        app.state.data=TennisData(settings,predictor_transport)
        app.state.llm=LLMClient(settings,llm_transport)
        app.state.index=KnowledgeIndex(settings,app.state.llm)
        app.state.provider=(settings, app.state.llm, app.state.index)
        app.state.local_chat = load_local() if not app.state.data.synthetic and not settings.llm_enabled else None
        yield

    app=FastAPI(title="MatchPoint Analysis",version="1.0.0",lifespan=lifespan)
    static=Path(__file__).with_name("static")
    app.mount("/static",StaticFiles(directory=static),name="static")

    @app.get("/",include_in_schema=False)
    def home():return FileResponse(static/"index.html")

    @app.get("/api/status")
    def status():
        settings, _, _ = app.state.provider
        return {**app.state.data.status(),"llm_configured":settings.llm_enabled,
                "local_suggestions": app.state.local_chat is not None and not settings.llm_enabled,
                "embedding_mode":settings.embedding_mode,"model":settings.llm_model if settings.llm_enabled else None}

    @app.get("/api/players")
    def players(q:str=Query("",max_length=120),limit:int=Query(30,ge=1,le=100),
                tour:Literal["ATP","WTA"]|None=None):
        return {"players":app.state.data.players(q,limit,tour)}

    @app.post("/api/analyze")
    def analyze(req:AnalyzeRequest):
        settings, llm, index = app.state.provider
        question=req.question.strip()
        if len(question)<2:raise HTTPException(422,"Enter a tennis question.")
        latest=app.state.data.status()["reference_date"]
        if not latest:raise HTTPException(422,"No match data is available.")
        as_of=req.as_of.isoformat() if req.as_of else latest
        if settings.data_mode=="connected" and req.as_of and req.as_of>date.today():raise HTTPException(422,"Reference date cannot be in the future.")
        try:
            run = AnalystRun(app.state.data,index,llm,settings,req.p1,req.p2,req.surface,as_of,question,req.history)
            result = run.run()
            if app.state.local_chat is not None and not settings.llm_enabled:
                try:
                    result["followup"] = app.state.local_chat.followup(run, result["answer"])
                except Exception:
                    result["warnings"].append("Local suggestions are unavailable. Match analysis is still available.")
            return result
        except DataError as exc:
            raise HTTPException(422,str(exc)) from exc

    return app

app=create_app()
