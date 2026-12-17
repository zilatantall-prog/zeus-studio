from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from backend.ai_engine import ask_ai

app = FastAPI(title="ZEUS STUDIO API", version="0.3.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

class PromptRequest(BaseModel):
    prompt: str
    history: list[dict] = []

@app.get("/health")
def health():
    return {"status": "ok", "project": "zeus-studio"}

@app.post("/api/ask")
def api_ask(req: PromptRequest):
    try:
        _, text = ask_ai(req.prompt, req.history)
        return {"text": text}
    except (SystemExit, Exception) as e:
        raise HTTPException(status_code=500, detail=str(e))

FRONTEND = Path(__file__).resolve().parent.parent / "frontend"
app.mount("/", StaticFiles(directory=str(FRONTEND), html=True), name="frontend")
