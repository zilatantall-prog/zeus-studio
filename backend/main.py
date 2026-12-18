from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from backend.ai_engine import ask_ai, generate_scenario
from backend.media_engine import search_media
from backend.voice_engine import generate_voice
from backend.video_engine import generate_video

app = FastAPI(title="ZEUS STUDIO API", version="0.7.1")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

STORAGE = Path(__file__).resolve().parent.parent / "storage"
AUDIO_DIR = STORAGE / "audio"
EXPORTS_DIR = STORAGE / "exports"
AUDIO_DIR.mkdir(parents=True, exist_ok=True)
EXPORTS_DIR.mkdir(parents=True, exist_ok=True)

app.mount("/audio", StaticFiles(directory=str(AUDIO_DIR)), name="audio")
app.mount("/exports", StaticFiles(directory=str(EXPORTS_DIR)), name="exports")

class PromptRequest(BaseModel):
    prompt: str
    history: list[dict] = []

class ScenarioRequest(BaseModel):
    topic: str
    num_scenes: int = 5

class VideoRequest(BaseModel):
    topic: str
    num_scenes: int = 3

class TTSRequest(BaseModel):
    text: str
    voice: str = "fr-FR-HenriNeural"

VIDEO_KEYWORDS = (
    "vidéo", "video", "documentaire", "scénario", "scenario",
    "film", "montage", "clip", "génère une vidéo", "genere une video",
    "crée une vidéo", "cree une video", "fais une vidéo", "fais une video",
    "assemble", "réalise une vidéo", "realise une video",
)

PERSONAL_OR_CHAT = (
    "bonjour", "salut", "bonsoir", "hello", "coucou", "merci", "ok", "oui", "non",
    "qui es", "qui t", "qui ta", "comment", "pourquoi", "tu es", "aide", "ça va", "ca va",
    "ma copine", "mon copain", "ma femme", "mon mari", "m'a trompé", "ma trompe",
    "tromper", "rupture", "je l'aime", "je souffre", "je suis triste", "j'ai mal",
    "mon cœur", "mon coeur", "amour", "elle m'a", "il m'a", "jaloux", "jalouse",
)

def looks_like_video_topic(prompt: str) -> bool:
    p = prompt.strip().lower()
    if len(p) < 8:
        return False
    if any(p.startswith(c) for c in PERSONAL_OR_CHAT):
        return False
    if any(k in p for k in PERSONAL_OR_CHAT):
        return False
    if any(k in p for k in VIDEO_KEYWORDS):
        return True
    if p.endswith("?"):
        return False
    words = p.split()
    # Un vrai sujet court sans mots personnels (ex: "La modernisation de l'armée ivoirienne")
    if 3 <= len(words) <= 8 and not any(w in p for w in ("je ", "j'", "moi ", "mon ", "ma ", "mes ", "tu ", "il ", "elle ")):
        return True
    return False

def enrich_scenes(scenes):
    enriched = []
    for s in scenes:
        query = s.get("visual_query", "")
        media = []
        err = None
        try:
            media = search_media(query, "video", per_page=3)
            if not media:
                media = search_media(query, "image", per_page=3)
        except Exception as e:
            err = str(e)
        s["media"] = media[0] if media else None
        if err:
            s["media_error"] = err
        try:
            if s.get("narration"):
                s["audio"] = generate_voice(s["narration"])
        except Exception as e:
            s["audio_error"] = str(e)
        enriched.append(s)
    return enriched

@app.get("/health")
def health():
    return {"status": "ok", "project": "zeus-studio"}

@app.post("/api/tts")
def api_tts(req: TTSRequest):
    try:
        return generate_voice(req.text, req.voice)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur TTS : {e}")

@app.post("/api/ask")
def api_ask(req: PromptRequest):
    try:
        if looks_like_video_topic(req.prompt):
            scenes = generate_scenario(req.prompt, 4)
            scenes = enrich_scenes(scenes)
            intro = f"J'ai préparé un scénario de {len(scenes)} scènes pour « {req.prompt} ». Voici les plans sélectionnés :"
            return {"text": intro, "scenes": scenes}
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
    return {"topic": req.topic, "scenes": enrich_scenes(scenes)}

@app.post("/api/video")
def api_video(req: VideoRequest):
    try:
        scenes = generate_scenario(req.topic, req.num_scenes)
        scenes = enrich_scenes(scenes)
        result = generate_video(scenes)
        return {"topic": req.topic, "video": result, "scenes": scenes}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur montage vidéo : {e}")

FRONTEND = Path(__file__).resolve().parent.parent / "frontend"
app.mount("/", StaticFiles(directory=str(FRONTEND), html=True), name="frontend")
