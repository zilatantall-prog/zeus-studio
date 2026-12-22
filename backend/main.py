import re
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from backend.ai_engine import ask_ai, generate_scenario
from backend.media_engine import ILLUS_DIR, select_media_for_scene
from backend.qc_engine import run_qc
from backend.topic_profile import build_topic_profile
from backend.voice_engine import generate_voice
from backend.video_engine import generate_video

app = FastAPI(title="ZEUS STUDIO API", version="0.8.0")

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
app.mount("/illustrations", StaticFiles(directory=str(ILLUS_DIR)), name="illustrations")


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


def _strip_accents(txt: str) -> str:
    return (
        txt.replace("é", "e").replace("è", "e").replace("ê", "e")
           .replace("à", "a").replace("â", "a")
           .replace("ù", "u").replace("û", "u")
           .replace("ô", "o").replace("î", "i").replace("ç", "c")
    )

def looks_like_video_topic(prompt: str) -> bool:
    raw = (prompt or "").strip().lower()
    if raw.startswith("/video") or raw.startswith("/documentaire") or raw.startswith("/scene"):
        return True

    p = _strip_accents(raw)

    personal = (
        "ma copine", "mon copain", "ma femme", "mon mari", "trompe",
        "rupture", "je l'aime", "je souffre", "je suis triste", "j'ai mal",
        "mon coeur", "amour", "elle m'a", "il m'a", "jaloux", "jalouse",
    )
    if any(k in p for k in personal):
        return False

    video_words = ("video", "documentaire", "scenario", "montage", "film")
    if not any(v in p for v in video_words):
        return False

    action_words = (
        "cree", "creer", "genere", "generer", "fais", "faire",
        "realise", "realiser", "fabrique", "fabriquer", "assemble", "assembler",
        "je veux", "donne moi", "prepare", "preparer",
    )
    if any(a in p for a in action_words):
        return True

    return False


def clean_topic(prompt: str) -> str:
    t = (prompt or "").strip()
    t = re.sub(r"^/video\s+", "", t, flags=re.IGNORECASE)
    t = re.sub(r"(?i)^(cr[ée]+e?|g[ée]n[èe]re?|fais|faire|r[ée]alise|fabrique)\s*(moi\s*)?(une\s+|un\s+)?(vid[ée]o|documentaire|sc[ée]nario|film)\s*(sur\s+|de\s+|concernant\s+)?", "", t).strip()
    return t or prompt


def enrich_scenes(scenes, topic):
    profile = build_topic_profile(topic)
    used_keys = set()
    enriched = []

    for s in scenes:
        s = select_media_for_scene(s, profile, used_keys)
        try:
            if s.get("narration"):
                s["audio"] = generate_voice(s["narration"])
        except Exception as e:
            s["audio_error"] = str(e)
        enriched.append(s)

    return enriched, profile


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
            topic = clean_topic(req.prompt)
            scenes = generate_scenario(topic, 4)
            scenes, profile = enrich_scenes(scenes, topic)
            qc = run_qc(scenes, profile)
            intro = f"J'ai préparé un scénario de {len(scenes)} scènes pour « {topic} ». Voici les plans sélectionnés :"
            return {"text": intro, "scenes": scenes, "qc": qc}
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
    scenes, profile = enrich_scenes(scenes, req.topic)
    qc = run_qc(scenes, profile)
    return {"topic": req.topic, "scenes": scenes, "qc": qc}


@app.post("/api/video")
def api_video(req: VideoRequest):
    try:
        scenes = generate_scenario(req.topic, req.num_scenes)
        scenes, profile = enrich_scenes(scenes, req.topic)
        qc = run_qc(scenes, profile)
        if not qc["approved"]:
            raise HTTPException(
                status_code=422,
                detail={"message": "Contrôle qualité échoué", "qc": qc},
            )
        result = generate_video(scenes)
        return {"topic": req.topic, "video": result, "scenes": scenes, "qc": qc}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur montage vidéo : {e}")


FRONTEND = Path(__file__).resolve().parent.parent / "frontend"
app.mount("/", StaticFiles(directory=str(FRONTEND), html=True), name="frontend")
