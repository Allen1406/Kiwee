# utils.py
import os
import json
import asyncio
import time
from collections import deque
from typing import Optional, Dict, Any, List, Tuple

import httpx
from dotenv import load_dotenv

load_dotenv()

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-3.5-turbo")
SERPAPI_KEY = os.getenv("SERPAPI_KEY")
REDIS_URL = os.getenv("REDIS_URL")
HISTORY_LIMIT = int(os.getenv("HISTORY_LIMIT", "500"))

# Redis async client (optional). We'll lazy-init to avoid import errors when not configured.
redis_client = None

async def init_redis():
    global redis_client
    if redis_client is not None:
        return redis_client
    if not REDIS_URL:
        return None
    try:
        import aioredis
        # If REDIS_URL missing scheme, try to add redis://
        url = REDIS_URL
        if not url.startswith("redis://") and not url.startswith("rediss://"):
            url = "redis://" + url
        redis_client = aioredis.from_url(url, encoding="utf-8", decode_responses=True)
        # Test connection
        await redis_client.ping()
        return redis_client
    except Exception as e:
        # If Redis not available, keep None and fallback to memory
        print("init_redis error:", e)
        redis_client = None
        return None

# In-memory fallback
_in_memory_history: Dict[str, deque] = {}

# ---------------- OpenAI chat via httpx ----------------
OPENAI_API_URL = "https://api.openai.com/v1/chat/completions"

async def call_chatgpt(messages: List[Dict[str,str]],
                       model: str = None,
                       temperature: float = 0.2,
                       max_tokens: int = 600,
                       timeout: float = 30.0) -> Dict[str, Any]:
    """
    Call OpenAI Chat Completion (async) via httpx.
    Returns a dict { 'text': str, 'raw': dict, 'usage': {...} }
    Raises an Exception on HTTP or API errors.
    """
    if model is None:
        model = OPENAI_MODEL

    if not OPENAI_API_KEY:
        raise RuntimeError("OPENAI_API_KEY is not set in environment")

    headers = {
        "Authorization": f"Bearer {OPENAI_API_KEY}",
        "Content-Type": "application/json",
    }
    # attach project header when using a project-scoped key
    OPENAI_PROJECT = os.getenv("OPENAI_PROJECT")  # new env var
    if OPENAI_PROJECT:
        headers["proj_dhK5LwtnXA57gAIOwF5BzIyz"] = OPENAI_PROJECT


    payload = {
        "model": model,
        "messages": messages,
        "temperature": float(temperature),
        "max_tokens": int(max_tokens),
        "n": 1,
    }

    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(OPENAI_API_URL, headers=headers, json=payload)
        try:
            resp.raise_for_status()
        except httpx.HTTPStatusError as e:
            # include response body for debugging
            text = resp.text
            raise RuntimeError(f"OpenAI API error: {resp.status_code} {text}") from e

        j = resp.json()
        # Extract assistant content safely (support different shapes)
        try:
            content = j["choices"][0]["message"]["content"]
        except Exception:
            # fallback: whole response to string
            content = json.dumps(j)
        usage = j.get("usage", {})
        return {"text": content, "raw": j, "usage": usage}

# ---------------- SerpAPI search (optional) ----------------
async def call_serpapi(query: str, num: int = 4) -> List[Dict[str, str]]:
    """
    Use SerpAPI to fetch SERP results (title, link, snippet).
    Returns [] if SERPAPI_KEY not configured.
    """
    if not SERPAPI_KEY:
        return []
    url = "https://serpapi.com/search.json"
    params = {"engine":"google", "q": query, "api_key": SERPAPI_KEY, "num": num}
    async with httpx.AsyncClient(timeout=10.0) as client:
        r = await client.get(url, params=params)
        try:
            r.raise_for_status()
        except Exception as e:
            print("SerpAPI error:", r.status_code, r.text)
            return []
        j = r.json()
        results = []
        for item in j.get("organic_results", [])[:num]:
            results.append({
                "title": item.get("title"),
                "link": item.get("link"),
                "snippet": item.get("snippet") or item.get("snippet_highlighted_words") or "",
                "source": item.get("displayed_link") or item.get("link")
            })
        return results

# ---------------- History helpers ----------------
async def append_history(user_id: str, entry: Dict[str, Any]) -> None:
    """
    Append a JSON-serializable entry to the user's history.
    Entry example: {"id": "...", "timestamp": 1234567, "query":"...", "summary":"...", "full_text":"..."}
    """
    # ensure basic fields
    entry = dict(entry)
    entry.setdefault("timestamp", int(time.time()))
    entry.setdefault("id", f"{user_id}:{entry['timestamp']}")
    # write to redis if available
    r = await init_redis()
    if r:
        key = f"history:{user_id}"
        await r.rpush(key, json.dumps(entry))
        # trim list to HISTORY_LIMIT
        await r.ltrim(key, -HISTORY_LIMIT, -1)
    else:
        dq = _in_memory_history.setdefault(user_id, deque(maxlen=HISTORY_LIMIT))
        dq.append(entry)

async def get_history(user_id: str, limit: int = 200, mode: str = "array") -> List[Dict]:
    """
    Retrieve history.
    mode: "array" (oldest->newest), "queue" (oldest->newest), "stack" (newest->oldest)
    """
    r = await init_redis()
    arr: List[Dict] = []
    if r:
        key = f"history:{user_id}"
        # LRANGE -limit -1 gets last `limit` items in chronological order (older->newer)
        vals = await r.lrange(key, -limit, -1)
        # if interpret bytes or strings
        arr = [json.loads(v) if isinstance(v, str) else json.loads(v.decode("utf-8")) for v in vals]
    else:
        dq = _in_memory_history.get(user_id, deque())
        arr = list(dq)[-limit:]

    if mode == "stack":
        arr = list(reversed(arr))
    return arr
