"""Small, reproducible exact-cosine vector retrieval with a SQLite vector cache.

Offline vectors are TF-IDF (not neural embeddings). API mode uses dense
embeddings through an OpenAI-compatible endpoint, cached by content/model.
"""
from __future__ import annotations
from pathlib import Path
from contextlib import closing
import hashlib, json, sqlite3, threading
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from .config import Settings
from .llm import LLMClient, LLMError

class KnowledgeIndex:
    def __init__(self, settings:Settings, llm:LLMClient):
        self.settings=settings
        self.llm=llm
        self.docs=json.loads(Path(__file__).with_name("knowledge.json").read_text(encoding="utf-8"))
        self.texts=[d["title"]+" "+d["text"] for d in self.docs]
        self.local=TfidfVectorizer(ngram_range=(1,2),sublinear_tf=True,stop_words="english")
        self.local_matrix=self.local.fit_transform(self.texts)
        self.lock=threading.Lock()
        self.dense=None
        self.settings.index_path.parent.mkdir(parents=True,exist_ok=True)

    def _dense_index(self):
        with self.lock:
            if self.dense is not None:return self.dense
            key=hashlib.sha256(json.dumps([self.settings.llm_base_url,self.settings.embedding_model,self.texts]).encode()).hexdigest()
            with closing(sqlite3.connect(self.settings.index_path)) as conn:
                conn.execute("CREATE TABLE IF NOT EXISTS vector_cache (corpus TEXT, doc_id TEXT, dims INTEGER, vector BLOB, PRIMARY KEY(corpus,doc_id))")
                rows=conn.execute("SELECT doc_id,dims,vector FROM vector_cache WHERE corpus=?",(key,)).fetchall()
                cached={r[0]:np.frombuffer(r[2],dtype=np.float32).copy() for r in rows if len(r[2])==4*r[1]}
                try:
                    matrix=np.array([cached[d["id"]] for d in self.docs],dtype=np.float32)
                    if matrix.ndim!=2 or not np.isfinite(matrix).all() or np.any(np.linalg.norm(matrix,axis=1)==0):raise ValueError
                except (KeyError,ValueError):
                    matrix=np.array(self.llm.embeddings(self.texts),dtype=np.float32)
                    if matrix.ndim!=2 or matrix.shape[0]!=len(self.docs) or matrix.shape[1]==0 or not np.isfinite(matrix).all() or np.any(np.linalg.norm(matrix,axis=1)==0):raise LLMError("Invalid embedding dimensions or values.")
                    conn.executemany("INSERT OR REPLACE INTO vector_cache VALUES(?,?,?,?)",[(key,d["id"],len(v),v.tobytes()) for d,v in zip(self.docs,matrix)])
                    conn.commit()
            self.dense=matrix/np.linalg.norm(matrix,axis=1,keepdims=True)
            return self.dense

    def search(self,query:str,k:int=3)->dict:
        query=query.strip()[:1000]
        warning=None
        method="TF-IDF cosine (local)"
        if self.settings.embedding_mode=="api":
            try:
                matrix=self._dense_index()
                vec=np.array(self.llm.embeddings([query])[0],dtype=np.float32)
                norm=np.linalg.norm(vec)
                if vec.ndim!=1 or len(vec)!=matrix.shape[1] or not np.isfinite(vec).all() or norm==0:raise LLMError("Embedding dimension mismatch.")
                scores=matrix@(vec/norm)
                method="Dense API embeddings + SQLite vector cache + cosine"
            except (LLMError,ValueError,sqlite3.Error) as exc:
                warning="Dense embedding retrieval unavailable; using local TF-IDF."
                scores=(self.local_matrix @ self.local.transform([query]).T).toarray().ravel()
        else:
            scores=(self.local_matrix @ self.local.transform([query]).T).toarray().ravel()
        order=np.argsort(-scores,kind="stable")[:min(max(k,1),len(self.docs))]
        hits=[{**self.docs[int(i)],"similarity":round(float(scores[i]),4)} for i in order if scores[i]>1e-8]
        return {"method":method,"hits":hits,"warning":warning}
