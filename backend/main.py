from fastapi import FastAPI, HTTPException, Request, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional
import os
import time
from utils import call_chatgpt, call_serpapi, append_history, get_history
from dotenv import load_dotenv
load_dotenv()

HOST = os.getenv("HOST", "127.0.0.1")
PORT = int(os.getenv("PORT", 8000))

app = FastAPI(title="Kiwee Backend")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # change to your frontend domain in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --------- Models ----------
class QueryRequest(BaseModel):
    q: str
    user_id: Optional[str] = None

class ExportRequest(BaseModel):
    user_id: str
    format: Optional[str] = "json"  # json or csv

# --------- Routes ----------
@app.post("/api/query")
async def api_query(req: QueryRequest, background_tasks: BackgroundTasks):
    if not req.q or not req.q.strip():
        raise HTTPException(status_code=400, detail="Query required")
    q = req.q.strip()

    # call ChatGPT and SERPAPI concurrently
    chat_task = call_chatgpt(q)
    search_task = call_serpapi(q)
    chat_res, search_res = await chat_task, await search_task

    # store history in background
    if req.user_id:
        item = {
            "id": f"{int(time.time()*1000)}",
            "timestamp": int(time.time()),
            "query": q,
            "summary": chat_res.get("summary"),
            "full_text": chat_res.get("full_text"),
            "sources": search_res
        }
        background_tasks.add_task(append_history, req.user_id, item)

    return {
        "summary": chat_res.get("summary"),
        "full_text": chat_res.get("full_text"),
        "sources": search_res
    }


@app.get("/api/status")
async def api_status():
    """Return simple status information for health checks."""
    return {"status": "ok"}

@app.get("/api/history")
async def api_history(user_id: str, mode: str = "array", limit: int = 200):
    if not user_id:
        raise HTTPException(status_code=400, detail="user_id required")
    arr = await get_history(user_id=user_id, limit=limit, mode=mode)
    return {"history": arr}

@app.post("/api/export-history")
async def export_history(req: ExportRequest):
    # simple export: return history inline (for large exports, stream a file)
    hist = await get_history(req.user_id, limit=10000, mode="array")
    if req.format == "csv":
        # build CSV string
        import csv, io
        output = io.StringIO()
        w = csv.writer(output)
        w.writerow(["id", "timestamp", "query", "summary", "full_text"])
        for h in hist:
            w.writerow([h.get("id"), h.get("timestamp"), h.get("query"), h.get("summary"), h.get("full_text")])
        return {"csv": output.getvalue()}
    return {"history": hist}
