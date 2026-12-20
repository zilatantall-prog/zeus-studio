import json
import os
import ssl
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

from dotenv import load_dotenv
from PIL import Image, ImageDraw

from backend.topic_profile import (
    build_queries,
    extract_scene_terms,
    norm,
)

ENV = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(ENV, override=True)

STORAGE = Path(__file__).resolve().parent.parent / "storage"
ILLUS_DIR = STORAGE / "illustrations"
ILLUS_DIR.mkdir(parents=True, exist_ok=True)


def _ssl_context():
    ctx = ssl.create_default_context()
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.maximum_version = ssl.TLSVersion.TLSv1_2
    if hasattr(ssl, "OP_IGNORE_UNEXPECTED_EOF"):
        ctx.options |= ssl.OP_IGNORE_UNEXPECTED_EOF
    return ctx


def _get_json(url, headers=None):
    h = {"User-Agent": "ZeusStudio/1.0"}
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, headers=h)
    with urllib.request.urlopen(req, timeout=60, context=_ssl_context()) as r:
        return json.load(r)


def _get_bytes(url):
    req = urllib.request.Request(url, headers={"User-Agent": "ZeusStudio/1.0"})
    with urllib.request.urlopen(req, timeout=120, context=_ssl_context()) as r:
        return r.read()


def search_pixabay(query, media_type="video", per_page=20):
    key = os.environ["PIXABAY_API_KEY"]
    endpoint = (
        "https://pixabay.com/api/videos/"
        if media_type == "video"
        else "https://pixabay.com/api/"
    )
    params = {
        "key": key,
        "q": query,
        "per_page": per_page,
        "safesearch": "true",
    }
    url = f"{endpoint}?{urllib.parse.urlencode(params)}"
    data = _get_json(url)
    results = []

    for hit in data.get("hits", []):
        if media_type == "video":
            variants = hit.get("videos", {})
            chosen = (
                variants.get("medium")
                or variants.get("large")
                or variants.get("small")
                or variants.get("tiny")
            )
            if chosen and chosen.get("url"):
                results.append({
                    "id": str(hit["id"]),
                    "type": "video",
                    "url": chosen["url"],
                    "width": chosen.get("width"),
                    "height": chosen.get("height"),
                    "duration": hit.get("duration"),
                    "tags": hit.get("tags", ""),
                    "title": "",
                    "description": "",
                    "page_url": hit.get("pageURL"),
                    "source": "pixabay",
                })
        else:
            if hit.get("largeImageURL"):
                results.append({
                    "id": str(hit["id"]),
                    "type": "image",
                    "url": hit["largeImageURL"],
                    "width": hit.get("imageWidth"),
                    "height": hit.get("imageHeight"),
                    "tags": hit.get("tags", ""),
                    "title": "",
                    "description": "",
                    "page_url": hit.get("pageURL"),
                    "source": "pixabay",
                })
    return results


def search_wikimedia(query, limit=8):
    params = {
        "action": "query",
        "format": "json",
        "generator": "search",
        "gsrsearch": query,
        "gsrnamespace": "6",
        "gsrlimit": str(limit),
        "prop": "imageinfo",
        "iiprop": "url|extmetadata",
        "iiurlwidth": "1280",
    }
    url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(params)
    data = _get_json(url)
    pages = data.get("query", {}).get("pages", {})
    results = []

    for page in pages.values():
        info = (page.get("imageinfo") or [{}])[0]
        img_url = info.get("thumburl") or info.get("url")
        if not img_url:
            continue
        title = page.get("title", "")
        results.append({
            "id": f"wm_{page.get('pageid')}",
            "type": "image",
            "url": img_url,
            "width": info.get("thumbwidth"),
            "height": info.get("thumbheight"),
            "tags": title,
            "title": title,
            "description": "",
            "page_url": info.get("descriptionurl"),
            "source": "wikimedia",
        })
    return results


def score_media(item, profile, scene_terms):
    text = norm(" ".join(str(item.get(k, "")) for k in ("tags", "title", "description")))

    if any(b in text for b in profile.get("banned", [])):
        return 0, "banned_category"

    anchors = profile.get("anchors", [])
    allowed = profile.get("allowed", [])

    ah = sum(1 for a in anchors if a and a in text)
    alh = sum(1 for a in allowed if a and a in text)
    sh = sum(1 for t in scene_terms if t and t in text)

    if profile.get("strict_model") and ah == 0:
        return 0, "model_anchor_missing"
    if ah == 0 and alh < 2:
        return 0, "no_relevant_anchor"

    return ah * 6 + alh + sh * 2, f"anchor={ah},allowed={alh},scene={sh}"


def _media_key(item):
    return f"{item.get('source')}::{item.get('id') or item.get('url')}"


def generate_illustration(scene, profile):
    name = f"illus_{uuid.uuid4().hex[:10]}.png"
    path = ILLUS_DIR / name

    img = Image.new("RGB", (720, 1280), "#0f172a")
    d = ImageDraw.Draw(img)

    d.rounded_rectangle([40, 40, 680, 1240], radius=28, fill="#111c33", outline="#334155", width=3)

    # Silhouette d'avion simplifiée
    d.polygon([(360, 260), (430, 380), (360, 420), (290, 380)], fill="#3b82f6")
    d.polygon([(360, 350), (540, 410), (360, 450), (180, 410)], fill="#60a5fa")
    d.polygon([(360, 420), (390, 520), (360, 500), (330, 520)], fill="#2563eb")

    y = 580
    lines = [
        "ILLUSTRATION TECHNIQUE",
        "Document généré par ZEUS STUDIO",
        "",
        f"Sujet : {profile.get('topic', '')}",
        f"Scène : {scene.get('visual_query', '')}",
        "",
        (scene.get("narration") or "")[:260],
    ]
    for line in lines:
        d.text((60, y), line, fill="#e2e8f0")
        y += 34

    img.save(path)

    return {
        "id": f"illus_{name}",
        "type": "image",
        "url": f"/illustrations/{name}",
        "local_path": str(path),
        "width": 720,
        "height": 1280,
        "tags": "illustration technique zeus",
        "title": "Illustration technique",
        "description": "Illustration générée, non photographique",
        "source": "zeus-illustration",
        "is_illustration": True,
    }


def select_media_for_scene(scene, profile, used_keys):
    terms = extract_scene_terms(scene)
    queries = build_queries(scene, profile)
    candidates = []

    for q in queries:
        for mt in ("video", "image"):
            try:
                items = search_pixabay(q, mt, 20)
            except Exception:
                continue
            for it in items:
                sc, reason = score_media(it, profile, terms)
                if sc > 0:
                    it["relevance"] = {"score": sc, "reason": reason, "query": q}
                    candidates.append(it)

    candidates.sort(key=lambda x: x.get("relevance", {}).get("score", 0), reverse=True)

    chosen = None
    for it in candidates:
        if _media_key(it) not in used_keys:
            chosen = it
            break

    if chosen is None:
        primary = profile.get("primary_anchor", "")
        vq = norm(scene.get("visual_query", ""))
        wm_queries = [primary, f"{primary} {vq}".strip()]
        for q in wm_queries:
            if not q:
                continue
            try:
                items = search_wikimedia(q, 8)
            except Exception:
                continue
            for it in items:
                sc, reason = score_media(it, profile, terms)
                if sc > 0 and _media_key(it) not in used_keys:
                    it["relevance"] = {"score": sc, "reason": reason, "query": q}
                    candidates.append(it)

        candidates.sort(key=lambda x: x.get("relevance", {}).get("score", 0), reverse=True)
        for it in candidates:
            if _media_key(it) not in used_keys:
                chosen = it
                break

    if chosen is None:
        chosen = generate_illustration(scene, profile)
        chosen["relevance"] = {
            "score": 0,
            "reason": "illustration_fallback_no_relevant_media",
            "query": "",
        }
        chosen["is_illustration"] = True
    else:
        chosen["is_illustration"] = False

    used_keys.add(_media_key(chosen))
    scene["media"] = chosen
    scene["validation"] = {
        "status": "illustration_fallback" if chosen.get("is_illustration") else "accepted",
        "relevance": chosen.get("relevance"),
    }
    return scene


def download_media(item, subfolder=None):
    """Télécharge un média dans storage/videos ou storage/images."""
    if subfolder is None:
        subfolder = "videos" if item["type"] == "video" else "images"

    folder = STORAGE / subfolder
    folder.mkdir(parents=True, exist_ok=True)

    ext = ".mp4" if item["type"] == "video" else ".jpg"
    filename = f"{item['type']}_{item['id']}{ext}"
    target = folder / filename

    if target.exists() and target.stat().st_size > 0:
        return target

    req = urllib.request.Request(item["url"], headers={"User-Agent": "ZeusStudio/1.0"})
    with urllib.request.urlopen(req, timeout=120, context=_ssl_context()) as r:
        target.write_bytes(r.read())
    return target
