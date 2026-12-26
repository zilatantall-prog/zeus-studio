import json, os, ssl, time, urllib.error, urllib.request
from pathlib import Path
from dotenv import load_dotenv

ENV = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(ENV, override=True)

STORAGE = Path(__file__).resolve().parent.parent / "storage"
VIDEOS_DIR = STORAGE / "videos"
VIDEOS_DIR.mkdir(parents=True, exist_ok=True)

BASE = os.environ.get("BYTEPLUS_BASE", "https://ark.ap-southeast.bytepluses.com")
MODEL = os.environ.get("BYTEPLUS_MODEL", "seedance-1-0-pro-250528")

def _ssl_ctx():
    ctx = ssl.create_default_context()
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.maximum_version = ssl.TLSVersion.TLSv1_2
    if hasattr(ssl, "OP_IGNORE_UNEXPECTED_EOF"):
        ctx.options |= ssl.OP_IGNORE_UNEXPECTED_EOF
    return ctx

def _req(url, method="GET", payload=None):
    key = os.environ["BYTEPLUS_API_KEY"]
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    })
    try:
        with urllib.request.urlopen(req, timeout=60, context=_ssl_ctx()) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"BytePlus HTTP {e.code} : {e.read().decode()[:400]}")

def generate_byteplus_video(prompt, duration=5, aspect_ratio="9:16", resolution="720p"):
    payload = {
        "model": MODEL,
        "content": [{"type": "text", "text": prompt}],
        "ratio": aspect_ratio,
        "duration": int(duration),
        "resolution": resolution,
        "watermark": False,
    }
    created = _req(f"{BASE}/api/v3/contents/generations/tasks", "POST", payload)
    task_id = created.get("id")
    if not task_id:
        raise RuntimeError(f"Pas de task_id : {created}")

    for _ in range(72):
        time.sleep(5)
        st = _req(f"{BASE}/api/v3/contents/generations/tasks/{task_id}")
        status = (st.get("status") or "").lower()
        if status == "succeeded":
            url = (st.get("content") or {}).get("video_url")
            if not url:
                raise RuntimeError(f"Pas d'URL dans la reponse : {st}")
            fname = f"bp_{int(time.time())}.mp4"
            out = VIDEOS_DIR / fname
            req = urllib.request.Request(url, headers={"User-Agent": "ZeusStudio/1.0"})
            with urllib.request.urlopen(req, timeout=180, context=_ssl_ctx()) as r:
                out.write_bytes(r.read())
            return {
                "id": f"bp_{task_id}",
                "type": "video",
                "url": url,
                "local_path": str(out),
                "source": f"byteplus-{MODEL}",
                "is_generated": True,
                "duration": int(duration),
                "tags": prompt[:120],
            }
        if status in ("failed", "cancelled"):
            raise RuntimeError(f"Tache echouee : {st}")
    raise TimeoutError("BytePlus timeout")

if __name__ == "__main__":
    r = generate_byteplus_video("avion de chasse supersonique en vol, vue aerienne, lumiere du jour", 5, "9:16", "720p")
    print("OK:", r["local_path"], r["source"])
