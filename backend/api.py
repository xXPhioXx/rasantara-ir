"""REST API yang memakai mesin pencari dari proyek IR asli."""
import os, re, threading
from functools import lru_cache
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Literal

app = FastAPI(title="Rasantara IR API", version="1.0.0")
origins = [x.strip() for x in os.getenv(
    "CORS_ORIGINS", "http://localhost:5500,http://127.0.0.1:5500,http://localhost:5173,http://127.0.0.1:5173"
).split(",") if x.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET", "POST"], allow_headers=["Content-Type"])
_lock = threading.Lock()

class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=180)
    method: Literal["BM25", "BM25-Field", "BM25-Field+QE", "Dense", "Hybrid"] = "Hybrid"
    mode: Literal["Resep", "Bahan"] = "Resep"
    top_k: int = Field(default=5, ge=1, le=10)

@lru_cache(maxsize=1)
def _engine():
    from retrieval import build_engine
    return build_engine()

def get_engine():
    with _lock:
        return _engine()

def split_text(value):
    return [x.strip() for x in str(value).replace("\r", "").split("--") if x.strip()]

@app.get("/api/health")
def health():
    return {"status": "online", "engine_ready": _engine.cache_info().currsize > 0}

@app.post("/api/search")
def search(payload: SearchRequest):
    query = payload.query.strip()
    if not query:
        raise HTTPException(status_code=422, detail="Kueri tidak boleh kosong.")
    try:
        engine = get_engine()
        search_fn = engine.cari_bahan if payload.mode == "Bahan" else engine.methods[payload.method]
        results = search_fn(query, payload.top_k)
        lookup = engine.df_final.set_index("doc_id")
        items = []
        for rank, row in enumerate(results.itertuples(index=False), 1):
            url = str(row.sumber)
            if not re.fullmatch(r"https://cookpad\.com/id/resep/\d+", url):
                continue
            recipe = lookup.loc[row.doc_id]
            items.append({
                "id": str(row.doc_id), "rank": rank, "title": str(row.Title),
                "score": round(float(row.score), 4), "source": url,
                "ingredients": split_text(recipe.Ingredients),
                "steps": split_text(recipe.Steps)
            })
        return {"query": query, "method": payload.method, "mode": payload.mode,
                "top_k": payload.top_k, "corpus_size": int(engine.n), "results": items}
    except HTTPException:
        raise
    except Exception as exc:
        import logging
        logging.exception("Pencarian gagal: %s", exc)
        raise HTTPException(status_code=503, detail="Mesin pencari belum siap. Periksa log backend.") from exc
