import re
from pathlib import Path
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from backend.ai_engine import ask_ai, generate_scenario
from backend.auth_engine import (
    generate_codes_batch, is_admin, list_codes,
    reset_device, revoke_code, verify_code_request,
)
from backend.media_engine import ILLUS_DIR, select_media_for_scene
from backend.qc_engine import run_qc
from backend.topic_profile import build_topic_profile
from backend.voice_engine import generate_voice
from backend.video_engine import generate_video

app = FastAPI(title="ZEUS STUDIO API", version="0.9.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

STORAGE = Path(__file__).resolve().parent.parent / "storage"
AUDIO_DIR = STORAGE / "audio"
EXPORTS_DIR = STORAGE / "exports"
for d in (AUDIO_DIR, EXPORTS_DIR, ILLUS_DIR):
    d.mkdir(parents=True, exist_ok=True)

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

class VerifyRequest(BaseModel):
    code: str
    device_id: str

class GenerateRequest(BaseModel):
    count: int = 1
    level: str = "video"
    owner_prefix: str = "user"

class CodeActionRequest(BaseModel):
    code: str


VIDEO_KEYWORDS = ("vidéo","video","documentaire","scénario","scenario","film","montage","clip","génère une vidéo","genere une video","crée une vidéo","cree une video","fais une vidéo","fais une video","assemble","réalise une vidéo","realise une video")
PERSONAL_OR_CHAT = ("bonjour","salut","bonsoir","hello","coucou","merci","ok","oui","non","qui es","qui t","qui ta","comment","pourquoi","tu es","aide","ça va","ca va","ma copine","mon copain","ma femme","mon mari","m'a trompé","ma trompe","tromper","rupture","je l'aime","je souffre","je suis triste","j'ai mal","mon cœur","mon coeur","amour","elle m'a","il m'a","jaloux","jalouse")


def _strip_accents(txt: str) -> str:
    return (txt.replace("é","e").replace("è","e").replace("ê","e")
               .replace("à","a").replace("â","a").replace("ù","u")
               .replace("û","u").replace("ô","o").replace("î","i").replace("ç","c"))


def looks_like_video_topic(prompt: str) -> bool:
    raw = (prompt or "").strip().lower()
    if raw.startswith("/video") or raw.startswith("/documentaire") or raw.startswith("/scene"):
        return True
    p = _strip_accents(raw)
    if any(k in p for k in PERSONAL_OR_CHAT):
        return False
    if not any(v in p for v in ("video","documentaire","scenario","montage","film")):
        return False
    actions = ("cree","creer","genere","generer","fais","faire","realise","realiser","fabrique","fabriquer","assemble","assembler","je veux","donne moi","prepare","preparer")
    return any(a in p for a in actions)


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


# ---------- Middleware d'authentification ----------
OPEN_API = {"/api/codes/verify"}

@app.middleware("http")
async def auth_middleware(request: Request, call_next):
    if request.method == "OPTIONS":
        return await call_next(request)
    path = request.url.path
    if path.startswith("/api/") and path not in OPEN_API:
        code = request.headers.get("X-Zeus-Code") or ""
        device = request.headers.get("X-Zeus-Device") or ""
        if path.startswith("/api/codes"):
            if not is_admin(code):
                return JSONResponse({"detail": "Code admin requis"}, status_code=403)
        else:
            if not verify_code_request(code, device):
                return JSONResponse({"detail": "Code invalide ou appareil non autorisé"}, status_code=401)
    return await call_next(request)


# ---------- Codes d'accès ----------
@app.post("/api/codes/verify")
def codes_verify(req: VerifyRequest):
    ok = verify_code_request(req.code, req.device_id)
    if not ok:
        raise HTTPException(status_code=401, detail="Code invalide ou appareil non autorisé")
    return {"ok": True, "level": "admin" if is_admin(req.code) else "member"}

@app.post("/api/codes/generate")
def codes_generate(req: GenerateRequest):
    created = generate_codes_batch(req.count, req.level, req.owner_prefix)
    return {"count": len(created), "level": req.level, "codes": created}

@app.get("/api/codes")
def codes_list():
    return {"codes": list_codes()}

@app.post("/api/codes/revoke")
def codes_revoke(req: CodeActionRequest):
    return {"revoked": revoke_code(req.code)}

@app.post("/api/codes/reset-device")
def codes_reset(req: CodeActionRequest):
    return {"reset": reset_device(req.code)}


# ---------- Routes existantes ----------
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
            raise HTTPException(status_code=422, detail={"message": "Contrôle qualité échoué", "qc": qc})
        result = generate_video(scenes)
        return {"topic": req.topic, "video": result, "scenes": scenes, "qc": qc}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur montage vidéo : {e}")


FRONTEND = Path(__file__).resolve().parent.parent / "frontend"
app.mount("/", StaticFiles(directory=str(FRONTEND), html=True), name="frontend")
