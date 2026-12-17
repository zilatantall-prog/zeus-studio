import json
import os
import ssl
import urllib.parse
import urllib.request
from pathlib import Path

from dotenv import load_dotenv

ENV = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(ENV, override=True)

STORAGE = Path(__file__).resolve().parent.parent / "storage"


def _ssl_context():
    ctx = ssl.create_default_context()
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.maximum_version = ssl.TLSVersion.TLSv1_2
    if hasattr(ssl, "OP_IGNORE_UNEXPECTED_EOF"):
        ctx.options |= ssl.OP_IGNORE_UNEXPECTED_EOF
    return ctx


def _get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "ZeusStudio/1.0"})
    with urllib.request.urlopen(req, timeout=60, context=_ssl_context()) as r:
        return json.load(r)


def search_media(query, media_type="video", per_page=5, lang="fr"):
    """Recherche sur Pixabay : media_type = 'video' ou 'image'."""
    key = os.environ["PIXABAY_API_KEY"]
    if media_type == "video":
        endpoint = "https://pixabay.com/api/videos/"
    else:
        endpoint = "https://pixabay.com/api/"

    params = {
        "key": key,
        "q": query,
        "per_page": per_page,
        "safesearch": "true",
        "lang": lang,
    }
    url = f"{endpoint}?{urllib.parse.urlencode(params)}"
    data = _get_json(url)

    results = []
    for hit in data.get("hits", []):
        if media_type == "video":
            variants = hit.get("videos", {})
            # Priorité au format medium/large pour avoir une bonne qualité sans être énorme
            chosen = (
                variants.get("medium")
                or variants.get("large")
                or variants.get("small")
                or variants.get("tiny")
            )
            if chosen and chosen.get("url"):
                results.append({
                    "id": hit["id"],
                    "type": "video",
                    "url": chosen["url"],
                    "width": chosen.get("width"),
                    "height": chosen.get("height"),
                    "duration": hit.get("duration"),
                    "tags": hit.get("tags", ""),
                    "page_url": hit.get("pageURL"),
                })
        else:
            if hit.get("largeImageURL"):
                results.append({
                    "id": hit["id"],
                    "type": "image",
                    "url": hit["largeImageURL"],
                    "width": hit.get("imageWidth"),
                    "height": hit.get("imageHeight"),
                    "tags": hit.get("tags", ""),
                    "page_url": hit.get("pageURL"),
                })
    return results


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


if __name__ == "__main__":
    print("=== Test Pixabay VIDÉOS : militaire / armée ===")
    videos = search_media("militaire armée", "video", per_page=3)
    for v in videos:
        print(f" - ID {v['id']} | {v['width']}x{v['height']} | {v['duration']}s | {v['tags'][:50]}")
    if videos:
        p = download_media(videos[0])
        print(f"✅ Vidéo téléchargée : {p} ({p.stat().st_size // 1024} Ko)")

    print("\n=== Test Pixabay IMAGES : hélicoptère militaire ===")
    images = search_media("hélicoptère militaire", "image", per_page=3)
    for i in images:
        print(f" - ID {i['id']} | {i['width']}x{i['height']} | {i['tags'][:50]}")
    if images:
        p = download_media(images[0])
        print(f"✅ Image téléchargée : {p} ({p.stat().st_size // 1024} Ko)")
