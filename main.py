"""
Quiz Engine – FastAPI Application Entry Point
=============================================
Run with:  uvicorn main:app --reload --port 8000
Docs at:   http://localhost:8000/docs
"""

from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from database import init_db
from routes.api import router

# ── App setup ─────────────────────────────────────────────────────────────────

app = FastAPI(
    title="Peblo Quiz Engine API",
    description=(
        "AI-powered content ingestion and adaptive quiz generation platform. "
        "Ingests educational PDFs → extracts structured content → generates quiz "
        "questions via LLM → serves adaptive quizzes through REST endpoints."
    ),
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Database initialisation ────────────────────────────────────────────────────

@app.on_event("startup")
def on_startup():
    init_db()
    print("✅  Database initialised.")

# ── Routes ────────────────────────────────────────────────────────────────────

app.include_router(router)

# ── Dev runner ────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
