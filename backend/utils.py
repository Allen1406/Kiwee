# helpers: OpenAI and SERP calls + Redis wrapper with fallback
import os
import asyncio
import time
from collections import deque
from typing import Optional, Dict, Any, List
import httpx
from dotenv import load_dotenv

load_dotenv()

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
SERPAPI_KEY = os.getenv("SERPAPI_KEY")
REDIS_URL = os.getenv("REDIS_URL")
HISTORY_LIMIT = int(os.getenv("HISTORY_LIMIT") or 500)

# --- OpenAI call (Chat Completions) ---
async def call_chatgpt(query: str, system_prompt: Optional[str] = None) -> Dict[str, str]:
    """
    Calls OpenAI Chat Completions endpoint and returns a dict with 'summary' and 'full_text'.
    - system_prompt: optional system-level instruction to make short summary first.
    """
    # If no OpenAI API key is configured, return an explanatory error response
    if not OPENAI_API_KEY:
        await asyncio.sleep(0.01)
        return {
            "summary": "Error: OPENAI_API_KEY not configured.",
            "full_text": "Please set OPENAI_API_KEY in the backend .env and restart the server to enable live responses."
        }

    url = "https://api.openai.com/v1/chat/completions"
    # We ask model to produce a short summary followed by detailed explanation in JSON-like format
    system_prompt = system_prompt or (
        "You are an assistant that first responds with a 1-2 sentence concise summary labeled SUMMARY, "
        "then an expanded explanation labeled DETAILED. Provide the output in plain text."
    )
    headers = {"Authorization": f"Bearer {OPENAI_API_KEY}"}

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": f"User query: {query}\n\nReturn a short SUMMARY (1-2 sentences) then a DETAILED explanation."}
    ]

    payload = {
        "model": "gpt-4o-mini",  # replace with your preferred model name if needed
        "messages": messages,
        "temperature": 0.2,
        "max_tokens": 800
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            resp = await client.post(url, json=payload, headers=headers)
            resp.raise_for_status()
        except httpx.HTTPStatusError as e:
            print(f"OpenAI API error: {e.response.status_code} - {e.response.text}")
            return {
                "summary": "Error: Unable to get response from OpenAI. Check your API key and quota.",
                "full_text": f"OpenAI API returned status {e.response.status_code}. Please verify your API key is valid and has available quota."
            }
        except Exception as e:
            print(f"OpenAI request error: {e}")
            return {
                "summary": "Error: Unable to connect to OpenAI.",
                "full_text": f"Connection error: {str(e)}"
            }
        j = resp.json()
        text = j["choices"][0]["message"]["content"].strip()
        # Try to split into summary/detailed heuristically
        # If model follows instructions, we expect "SUMMARY:" then "DETAILED:" or similar.
        lower = text.lower()
        summary, detailed = None, None
        # naive heuristics
        if "summary" in lower and "detailed" in lower:
            # try splitting by 'detailed'
            try:
                parts = text.split("\n")
                # find first non-empty lines for summary until 'detailed' label
                s_parts = []
                d_parts = []
                mode = "s"
                for line in parts:
                    if "detailed" in line.lower():
                        mode = "d"
                        continue
                    if mode == "s":
                        s_parts.append(line)
                    else:
                        d_parts.append(line)
                summary = " ".join(p.strip() for p in s_parts if p.strip())
                detailed = " ".join(p.strip() for p in d_parts if p.strip())
            except Exception:
                summary = None
        if not summary:
            # fallback: first sentence as summary
            first_sentence = text.split(".")[0].strip()
            summary = first_sentence + "." if first_sentence else text
            detailed = text
        return {"summary": summary, "full_text": detailed}

# --- SerpAPI call ---
async def call_serpapi(query: str, num: int = 4) -> List[Dict[str, Any]]:
    """
    Returns a list of {title, link, snippet, source} results. If SERPAPI_KEY not set, returns empty list.
    """
    if not SERPAPI_KEY:
        # Simulate async operation with small delay
        await asyncio.sleep(0.01)
        return []
    url = "https://serpapi.com/search.json"
    params = {
        "engine": "google",
        "q": query,
        "api_key": SERPAPI_KEY,
        "num": num
    }
    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            r = await client.get(url, params=params)
            r.raise_for_status()
            j = r.json()
            results = []
            # serpapi returns 'organic_results'
            for item in j.get("organic_results", [])[:num]:
                results.append({
                    "title": item.get("title"),
                    "link": item.get("link"),
                    "snippet": item.get("snippet") or item.get("snippet"),
                    "source": item.get("displayed_link") or item.get("link")
                })
            return results
    except httpx.HTTPError as e:
        print(f"SerpAPI error: {e}")
        return []

# --- History manager with Redis fallback ---
# We'll attempt to use aioredis if REDIS_URL is set. Otherwise use in-memory dict of deques.
redis_client = None
try:
    if REDIS_URL:
        import aioredis
        redis_client = aioredis.from_url(REDIS_URL)
except Exception:
    redis_client = None

# In-memory fallback
_in_memory_history: Dict[str, deque] = {}

async def append_history(user_id: str, item: dict):
    """Append to Redis list (right push) with maxlen or in-memory deque fallback"""
    item_with_ts = dict(item)
    item_with_ts["stored_at"] = int(time.time())
    if redis_client:
        # store as JSON string
        import json
        key = f"history:{user_id}"
        await redis_client.rpush(key, json.dumps(item_with_ts))
        # trim to HISTORY_LIMIT
        await redis_client.ltrim(key, -HISTORY_LIMIT, -1)
    else:
        dq = _in_memory_history.setdefault(user_id, deque(maxlen=HISTORY_LIMIT))
        dq.append(item_with_ts)

async def get_history(user_id: str, limit: int = 200, mode: str = "array") -> List[dict]:
    """
    mode: array (default) => oldest->newest
          stack => newest->oldest
          queue => oldest->newest (same as array)
    """
    if redis_client:
        import json
        key = f"history:{user_id}"
        # fetch entire list (capped by limit)
        vals = await redis_client.lrange(key, -limit, -1)
        arr = [json.loads(v) for v in vals]
    else:
        dq = _in_memory_history.get(user_id, deque())
        arr = list(dq)[-limit:]
    if mode == "stack":
        arr = list(reversed(arr))
    return arr
