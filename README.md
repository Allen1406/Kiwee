# Kiwee — AI Powered Smart Search Engine (Full Code)

This repository contains a production-ready scaffold for Kiwee:
- FastAPI backend (OpenAI + SerpAPI + Redis fallback)
- React frontend (Vite + Tailwind)
- History implemented using deque (Redis-backed list recommended)

## Local setup

### Backend
1. `cd backend`
2. `python -m venv venv && source venv/bin/activate`
3. `pip install -r requirements.txt`
4. copy `.env.example` to `.env` and fill keys (OPENAI_API_KEY required for real AI)
5. `uvicorn main:app --reload --port 8000`

### Frontend
1. `cd frontend`
2. `npm install`
3. `npx tailwindcss -i ./src/styles.css -o ./dist/output.css --watch` (or use PostCSS integration)
4. `npm run dev` (served at `http://localhost:5173`)

## Environment variables
See `backend/.env.example`.

## Notes
- Redis is optional; without Redis the history is in-memory and lost on restart.
- SerpAPI integration is optional: set `SERPAPI_KEY` to see related sites.
- This is a scaffold; add authentication, production CORS, TLS, and monitoring before full production deployment.