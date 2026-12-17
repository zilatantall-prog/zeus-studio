from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from backend.ai_engine import ask_ai, generate_scenario
from backend.media_engine import search_media

app = FastAPI(title="ZEUS STUDIO API", version="0.4.1")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

class PromptRequest(BaseModel):
    prompt: str
    history: list[dict] = []

class ScenarioRequest(BaseModel):
    topic: str
    num_scenes: int = 5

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

@app.post("/api/scenario")
def api_scenario(req: ScenarioRequest):
    try:
        scenes = generate_scenario(req.topic, req.num_scenes)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur scénario : {e}")

    enriched = []
    for s in scenes:
        query = s.get("visual_query", "")
        media = []
        err = None
        try:
            media = search_media(query, "video", per_page=1)
            if not media:
                media = search_media(query, "image", per_page=1)
        except Exception as e:
            err = str(e)
        s["media"] = media[0] if media else None
        if err:
            s["media_error"] = err
        enriched.append(s)

    return {"topic": req.topic, "scenes": enriched}

FRONTEND = Path(__file__).resolve().parent.parent / "frontend"
app.mount("/", StaticFiles(directory=str(FRONTEND), html=True), name="frontend")
