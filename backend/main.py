# main.py
import os
import time
from typing import Optional, List, Dict, Any
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv
from utils import call_chatgpt, call_serpapi, append_history, get_history

load_dotenv()

HOST = os.getenv("HOST", "127.0.0.1")
PORT = int(os.getenv("PORT", 8000))

app = FastAPI(title="Kiwee Backend")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # change for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class SearchRequest(BaseModel):
    user_id: str
    query: str
    context: Optional[List[Dict[str,str]]] = None  # optional conversation context

class SearchResponse(BaseModel):
    answer: str
    sources: List[Dict[str,str]] = []
    usage: Optional[Dict[str, Any]] = None

@app.post("/api/search", response_model=SearchResponse)
async def api_search(req: SearchRequest):
    # Basic validation
    if not req.query or not req.query.strip():
        raise HTTPException(status_code=400, detail="Empty query")

    # optionally fetch related links via SerpAPI (non-blocking)
    serp_results = await call_serpapi(req.query, num=3)

    # build messages for OpenAI
    system_msg = {
        "role": "system",
        "content": (
            "You are Kiwee, a concise and helpful search assistant. Provide a 2-3 sentence summary, "
            "followed by up to 4 bullet points with actionable details. If you use external facts, mention Sources."
        )
    }
    messages = [system_msg]
    # include optional context (if provided)
    if req.context:
        for c in req.context:
            # each context item should be {"role":"user"/"assistant","content": "..."}
            messages.append(c)
    messages.append({"role":"user", "content": req.query})

    # call ChatGPT
    try:
        resp = await call_chatgpt(messages, model=None)  # uses default model from utils
        answer = resp["text"]
        usage = resp.get("usage", {})
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    # store in history (non-blocking)
    hist_entry = {
        "query": req.query,
        "summary": (answer.split("\n\n")[0] if answer else ""),
        "full_text": answer,
        "timestamp": int(time.time())
    }
    # append_history is async, but we don't want to block main response
    # so schedule it in background using ensure_future
    try:
        asyncio_task = append_history(req.user_id, hist_entry)
        # schedule it without awaiting
        import asyncio
        asyncio.create_task(asyncio_task)
    except Exception:
        # continue silently if append fails
        pass

    return {"answer": answer, "sources": serp_results, "usage": usage}

@app.post("/api/export-history")
async def export_history(user_id: str, format: str = "json"):
    hist = await get_history(user_id, limit=10000, mode="array")
    if format == "csv":
        import csv, io
        output = io.StringIO()
        w = csv.writer(output)
        w.writerow(["id", "timestamp", "query", "summary", "full_text"])
        for h in hist:
            w.writerow([h.get("id"), h.get("timestamp"), h.get("query"), h.get("summary"), h.get("full_text")])
        return {"csv": output.getvalue()}
    return {"history": hist}
