import os, ssl, time, urllib.request
from pathlib import Path
from dotenv import load_dotenv

ENV = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(ENV, override=True)

STORAGE = Path(__file__).resolve().parent.parent / "storage"
VIDEOS_DIR = STORAGE / "videos"
VIDEOS_DIR.mkdir(parents=True, exist_ok=True)

DEFAULT_MODEL = "wan-2.2"
DEFAULT_RESOLUTION = "480p"
DEFAULT_DURATION = 4

def _ssl_ctx():
    ctx = ssl.create_default_context()
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.maximum_version = ssl.TLSVersion.TLSv1_2
    if hasattr(ssl, "OP_IGNORE_UNEXPECTED_EOF"):
        ctx.options |= ssl.OP_IGNORE_UNEXPECTED_EOF
    return ctx

def generate_ai_video(prompt, duration=None, aspect_ratio="9:16", model=None, resolution=None):
    key = os.environ.get("MAGIC_HOUR_API_KEY")
    if not key:
        raise RuntimeError("MAGIC_HOUR_API_KEY manquante dans .env")

    dur = int(duration or DEFAULT_DURATION)
    model = model or DEFAULT_MODEL
    res = resolution or DEFAULT_RESOLUTION

    try:
        from magic_hour import Client
    except Exception as e:
        raise RuntimeError(f"SDK magic_hour indisponible : {e}")

    client = Client(token=key)

    try:
        result = client.v1.text_to_video.generate(
            end_seconds=float(dur),
            aspect_ratio=aspect_ratio,
            model=model,
            resolution=res,
            style={"prompt": prompt},
        )
    except Exception as e:
        raise RuntimeError(f"Erreur Magic Hour : {e}")

    url = None
    dl_obj = getattr(result, "download", None)
    if dl_obj is not None:
        if isinstance(dl_obj, dict):
            url = dl_obj.get("url")
        else:
            url = getattr(dl_obj, "url", None)
    if not url and isinstance(result, dict):
        url = result.get("video_url") or result.get("url")
    else:
        url = getattr(result, "video_url", None) or getattr(result, "url", None)

    if not url:
        raise RuntimeError(f"Pas d'URL vidéo dans la réponse : {str(result)[:300]}")

    fname = f"ai_{model.replace('.', '_')}_{int(time.time())}.mp4"
    out = VIDEOS_DIR / fname
    req = urllib.request.Request(url, headers={"User-Agent": "ZeusStudio/1.0"})
    with urllib.request.urlopen(req, timeout=180, context=_ssl_ctx()) as r:
        out.write_bytes(r.read())

    return {
        "id": f"mh_{int(time.time())}",
        "type": "video",
        "url": url,
        "local_path": str(out),
        "source": f"magic-hour-{model}",
        "is_generated": True,
        "duration": dur,
        "tags": prompt[:120],
    }
