"""OpenAI-compatible HTTP client. No API key is exposed to the browser."""
from __future__ import annotations
from typing import Any
import httpx
from .config import Settings

class LLMError(Exception):
    pass

class LLMClient:
    def __init__(self, settings: Settings, transport: httpx.BaseTransport | None=None):
        self.settings=settings
        self.transport=transport

    def _post(self,path:str,body:dict)->dict:
        headers={"Content-Type":"application/json"}
        if self.settings.llm_api_key:
            headers["Authorization"]="Bearer "+self.settings.llm_api_key
        try:
            with httpx.Client(timeout=self.settings.timeout_seconds,transport=self.transport,trust_env=False) as c:
                r=c.post(self.settings.llm_base_url+path,json=body,headers=headers)
                r.raise_for_status()
                data=r.json()
            if not isinstance(data,dict): raise ValueError("not a JSON object")
            return data
        except httpx.HTTPStatusError as exc:
            raise LLMError(f"LLM provider returned HTTP {exc.response.status_code}. Check the model, credentials and quota.") from exc
        except (httpx.HTTPError,ValueError) as exc:
            raise LLMError("LLM provider unavailable or returned invalid JSON.") from exc

    def chat(self,messages:list[dict],tools:list[dict]|None=None)->dict:
        body={"model":self.settings.llm_model,"messages":messages}
        if tools: body["tools"]=tools; body["tool_choice"]="auto"
        r=self._post("/chat/completions",body)
        try:
            msg=r["choices"][0]["message"]
            if not isinstance(msg,dict): raise TypeError
            return {"role":"assistant","content":msg.get("content") or "",
                    **({"tool_calls":msg["tool_calls"]} if msg.get("tool_calls") else {})}
        except (KeyError,IndexError,TypeError) as exc: raise LLMError("Unexpected chat completion response.") from exc

    def embeddings(self,texts:list[str])->list[list[float]]:
        r=self._post("/embeddings",{"model":self.settings.embedding_model,"input":texts})
        try:
            rows=sorted(r["data"],key=lambda x:x["index"])
            if [x["index"] for x in rows]!=list(range(len(texts))): raise ValueError
            return [x["embedding"] for x in rows]
        except (KeyError,TypeError,ValueError) as exc: raise LLMError("Unexpected embedding response.") from exc
