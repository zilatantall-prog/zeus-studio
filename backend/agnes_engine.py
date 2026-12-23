import json, os, ssl, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path
from dotenv import load_dotenv

ENV = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(ENV, override=True)

STORAGE = Path(__file__).resolve().parent.parent / "storage"
VIDEOS_DIR = STORAGE / "videos"
VIDEOS_DIR.mkdir(parents=True, exist_ok=True)

# Base URL internationale officielle (sans /v1 pour pouvoir construire /v1/videos et /agnesapi)
BASE = "https://apihub.agnes-ai.com"
MODEL = os.environ.get("AGNES_MODEL", "agnes-video-2.5-flash")

def _ssl_ctx():
    ctx = ssl.create_default_context()
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.maximum_version = ssl.TLSVersion.TLSv1_2
    if hasattr(ssl, "OP_IGNORE_UNEXPECTED_EOF"):
        ctx.options |= ssl.OP_IGNORE_UNEXPECTED_EOF
    return ctx

def _req(url, method="GET", payload=None):
    key = os.environ["AGNES_API_KEY"]
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(
        url, data=data, method=method,
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=120, context=_ssl_ctx()) as r:
        return json.load(r)

def generate_agnes_video(prompt, duration=5, aspect_ratio="9:16"):
    payload = {
        "model": MODEL,
        "prompt": prompt,
        "seconds": str(duration),
        "mode": "text",
        "size": "720P",
        "aspect_ratio": aspect_ratio,
    }
    created = _req(f"{BASE}/v1/videos", method="POST", payload=payload)
    video_id = created.get("video_id") or created.get("id") or created.get("task_id")
    if not video_id:
        raise RuntimeError(f"Réponse inattendue à la création : {created}")

    # Interrogation asynchrone
    for _ in range(60):
        time.sleep(5)
        query_url = f"{BASE}/agnesapi?video_id={urllib.parse.quote(str(video_id))}&model_name={MODEL}"
        status = _req(query_url)
        st = (status.get("status") or "").lower()
        url = status.get("url")
        if st == "completed" and url:
            out = VIDEOS_DIR / "agnes_test.mp4"
            req = urllib.request.Request(url, headers={"User-Agent": "ZeusStudio/1.0"})
            with urllib.request.urlopen(req, timeout=180, context=_ssl_ctx()) as r:
                out.write_bytes(r.read())
            return {"video_id": video_id, "path": str(out), "size_kb": out.stat().st_size // 1024}
        if st == "failed":
            raise RuntimeError(f"Génération échouée : {status}")
    raise TimeoutError("Délai dépassé pour la génération vidéo Agnes")
