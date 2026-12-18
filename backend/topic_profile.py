import re
import unicodedata


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9\- ]+", " ", s).strip()


ALIASES = {
    "l-15": [
        "l-15", "l15", "jl-10", "jl10", "hongdu l-15", "hongdu jl-10",
        "l-15 falcon", "l-15b", "falcon jet trainer",
    ],
}

CATS = {
    "aircraft": {
        "triggers": [
            "avion", "aviation", "aerien", "jet", "chasse", "drone",
            "helicoptere", "l-15", "jl-10", "hongdu", "falcon",
        ],
        "allowed": [
            "aircraft", "airplane", "plane", "jet", "aviation", "cockpit",
            "air force", "airforce", "military aircraft", "trainer",
            "fighter", "hongdu", "l-15", "jl-10", "falcon", "aerial", "flight",
        ],
        "banned": [
            "food", "cooking", "vegetable", "kitchen", "fish", "underwater",
            "coral", "nature", "landscape", "forest", "snow", "tank",
            "armored", "car", "train", "animal", "dog", "cat", "flower",
            "city", "people", "woman", "man", "child", "fruit", "meal",
        ],
    }
}


def build_topic_profile(topic):
    t = norm(topic)
    cat = "aircraft" if any(x in t for x in CATS["aircraft"]["triggers"]) else "generic"

    anchors = []
    for k, vals in ALIASES.items():
        if k in t or any(v in t for v in vals):
            anchors.extend(vals)

    words = [w for w in t.split() if len(w) > 2]
    anchors.extend(words[:5])
    anchors = list(dict.fromkeys([norm(a) for a in anchors if a]))

    allowed = CATS.get(cat, {}).get("allowed", [])
    banned = [b for b in CATS.get(cat, {}).get("banned", []) if b not in t]
    strict = any(a in t for a in ("l-15", "l15", "jl-10", "jl10"))

    return {
        "topic": topic,
        "normalized": t,
        "category": cat,
        "anchors": anchors,
        "allowed": allowed,
        "banned": banned,
        "primary_anchor": anchors[0] if anchors else (words[0] if words else ""),
        "strict_model": strict,
    }


def extract_scene_terms(scene):
    text = norm((scene.get("visual_query") or "") + " " + (scene.get("narration") or ""))
    return [w for w in text.split() if len(w) > 2][:12]


def build_queries(scene, profile):
    vq = norm(scene.get("visual_query") or "")
    primary = profile.get("primary_anchor") or ""
    qs = []

    if vq:
        qs.append(f"{primary} {vq}".strip())
    qs.append(primary)

    for a in profile.get("anchors", [])[:4]:
        if a != primary:
            qs.append(f"{a} aircraft")

    if vq:
        qs.append(vq)

    allowed = profile.get("allowed") or []
    if allowed:
        qs.append(f"{vq} {allowed[0]}".strip())

    return list(dict.fromkeys([q for q in qs if q]))
