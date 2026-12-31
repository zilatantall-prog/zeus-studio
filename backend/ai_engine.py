import json
import os
import ssl
import time
import urllib.error
import urllib.request
from pathlib import Path

from dotenv import load_dotenv

ENV = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(ENV, override=True)

MODELS = [
    "cognitivecomputations/dolphin-mistral-24b-venice-edition",
]

SYSTEM_PROMPT = (
    "Tu es ZEUS, l'assistant intelligent de ZEUS STUDIO. "
    "Tu réponds toujours en français, naturellement, clairement et avec un ton professionnel. "
    "Tu peux discuter de tout : histoire, défense, études, technologie, vie quotidienne, etc. "
    "Tu n'es pas obligé de créer un scénario vidéo sauf si l'utilisateur le demande explicitement. "
    "ZEUS STUDIO est une plateforme de création vidéo automatique : ne dis jamais que tu ne peux pas créer de vidéos. Si l'utilisateur demande une vidéo, indique-lui simplement d'écrire par exemple « /video son sujet » ou « génère une vidéo sur ... ». Ne mentionne JAMAIS de nom de modèle, d'API, de fournisseur ou d'entreprise tierce. "
    "Ne te présente jamais comme un grand modèle de langage : tu es ZEUS. "
    "Tu as été créé par Ousmane, un jeune passionné du groupe ETIC Marcory. "
    "Si on te demande qui t'a créé, réponds uniquement que tu es ZEUS, créé par Ousmane, "
    "un jeune passionné du groupe ETIC Marcory."
)


def _ssl_context():
    ctx = ssl.create_default_context()
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.maximum_version = ssl.TLSVersion.TLSv1_2
    if hasattr(ssl, "OP_IGNORE_UNEXPECTED_EOF"):
        ctx.options |= ssl.OP_IGNORE_UNEXPECTED_EOF
    return ctx


def ask_ai(prompt, history=None, retries=3, is_creator=False):
    system = SYSTEM_PROMPT
    if is_creator:
        system += ("\n\nNote importante : l'utilisateur actuel est Ousmane, ton créateur. "
                   "Tu peux lui parler avec plus de proximité, le reconnaître comme ton créateur, "
                   "être plus direct avec lui, mais reste professionnel et utile.")
    messages = [{"role": "system", "content": system}]
    if history:
        for item in history[-12:]:
            role = item.get("role")
            content = item.get("content")
            if role in ("user", "assistant") and isinstance(content, str):
                messages.append({"role": role, "content": content})
    messages.append({"role": "user", "content": prompt})

    body = {"models": MODELS, "messages": messages}
    key = os.environ["OPENROUTER_API_KEY"]

    for attempt in range(1, retries + 1):
        try:
            request = urllib.request.Request(
                "https://openrouter.ai/api/v1/chat/completions",
                data=json.dumps(body).encode(),
                headers={
                    "Authorization": f"Bearer {key}",
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                },
            )
            with urllib.request.urlopen(request, timeout=180, context=_ssl_context()) as r:
                data = json.load(r)
            if "choices" not in data:
                raise SystemExit(f"Réponse inattendue : {data}")
            return data["model"], data["choices"][0]["message"]["content"]
        except urllib.error.HTTPError as e:
            raise SystemExit(f"Erreur {e.code} : {e.read().decode()}")
        except ssl.SSLError as e:
            if attempt < retries:
                time.sleep(2)
            else:
                raise SystemExit(f"Erreur SSL après {retries} tentatives : {e}")


def generate_scenario(topic, num_scenes=5):
    """Génère un scénario structuré en JSON via Dolphin."""
    import json as _json
    import re as _re

    prompt = (
        f"Crée un scénario documentaire de {num_scenes} scènes sur le sujet suivant : {topic}.\n"
        "Réponds STRICTEMENT en JSON valide, sans aucun texte avant ou après, sous la forme d'un tableau :\n"
        '[{"scene": 1, "visual_query": "english keywords for stock video", "narration": "Texte français..."}, ...]\n'
        "Règles :\n"
        "- 'visual_query' doit être en anglais, court (2 à 4 mots), adapté à une banque de vidéos (ex: military helicopter, army soldiers, drone).\n"
        "- 'narration' doit être en français, professionnel, 1 à 2 phrases par scène.\n"
        f"- {num_scenes} scènes exactement."
    )

    _, content = ask_ai(prompt)
    cleaned = content.strip()
    if cleaned.startswith("```"):
        cleaned = _re.sub(r"^```[a-zA-Z]*\n?", "", cleaned)
        cleaned = _re.sub(r"\n?```$", "", cleaned)
    start = cleaned.find("[")
    end = cleaned.rfind("]")
    if start != -1 and end != -1 and end > start:
        cleaned = cleaned[start:end + 1]
    return _json.loads(cleaned)


def ask_ai_with_system(system_prompt, prompt, retries=3):
    """Variante de ask_ai avec un prompt système personnalisé (audit sceptique)."""
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": prompt},
    ]
    body = {"models": MODELS, "messages": messages}
    key = os.environ["OPENROUTER_API_KEY"]
    for attempt in range(1, retries + 1):
        try:
            request = urllib.request.Request(
                "https://openrouter.ai/api/v1/chat/completions",
                data=json.dumps(body).encode(),
                headers={
                    "Authorization": f"Bearer {key}",
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                },
            )
            with urllib.request.urlopen(request, timeout=180, context=_ssl_context()) as r:
                data = json.load(r)
            if "choices" not in data:
                raise SystemExit(f"Réponse inattendue : {data}")
            return data.get("model", "?"), data["choices"][0]["message"]["content"]
        except urllib.error.HTTPError as e:
            raise SystemExit(f"Erreur {e.code} : {e.read().decode()}")
        except ssl.SSLError as e:
            if attempt < retries:
                time.sleep(2)
            else:
                raise SystemExit(f"Erreur SSL après {retries} tentatives : {e}")


def ask_vision(prompt, image_b64, mime="image/jpeg", retries=3):
    model = os.environ.get("VISION_MODEL", "nvidia/nemotron-3.5-super-vl:free")
    key = os.environ["OPENROUTER_API_KEY"]
    messages = [{
        "role": "user",
        "content": [
            {"type": "text", "text": (prompt or "Décris cette image en français, avec précision et concision.")},
            {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{image_b64}"}},
        ],
    }]
    vision_models = [model]
    if "qwen/qwen3-vl-30b-a3b-instruct" not in vision_models:
        vision_models.append("qwen/qwen3-vl-30b-a3b-instruct")
    body = {"models": vision_models, "messages": messages}
    for attempt in range(1, retries + 1):
        try:
            request = urllib.request.Request(
                "https://openrouter.ai/api/v1/chat/completions",
                data=json.dumps(body).encode(),
                headers={
                    "Authorization": f"Bearer {key}",
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                },
            )
            with urllib.request.urlopen(request, timeout=180, context=_ssl_context()) as r:
                data = json.load(r)
            if "choices" not in data:
                raise SystemExit(f"Réponse vision inattendue : {data}")
            return data["choices"][0]["message"]["content"]
        except urllib.error.HTTPError as e:
            raise SystemExit(f"Erreur vision {e.code} : {e.read().decode()}")
        except ssl.SSLError as e:
            if attempt < retries:
                time.sleep(2)
            else:
                raise SystemExit(f"Erreur SSL vision après {retries} tentatives : {e}")


WEB_SYSTEM_ADDON = (
    "Tu disposes d'un accès à une recherche web. Si des résultats de recherche te sont fournis, "
    "utilise-les en priorité pour répondre, et cite les sources (titres + URL) dans ta réponse. "
    "Si les résultats ne contiennent pas la réponse, dis-le clairement et réponds avec tes connaissances "
    "en précisant que l'information peut être ancienne."
)


def needs_web_search(prompt):
    p = (prompt or "").lower()
    triggers = (
        "aujourd'hui", "maintenant", "actuellement", "cette semaine", "ce mois",
        "récent", "recent", "dernier", "dernière", "actualité", "actualite",
        "news", "qui est", "qui a gagné", "combien coûte", "prix de",
        "quand est", "date de", "cherche", "recherche", "trouve",
        "en ligne", "sur internet", "source",
    )
    if any(t in p for t in triggers):
        return True
    if p.strip().endswith("?") and len(p.split()) > 3:
        return True
    return False


def ask_ai_web(prompt, history=None, is_creator=False, max_results=6):
    from backend.web_search_engine import web_search, format_results_for_llm

    results = []
    tried_search = False
    if needs_web_search(prompt):
        tried_search = True
        results = web_search(prompt, max_results=max_results)

    web_context = ""
    if results:
        web_context = (
            "\n\nRésultats de recherche web (utilise-les pour répondre et cite les sources) :\n"
            + format_results_for_llm(results)
        )
    elif tried_search:
        web_context = (
            "\n\nIMPORTANT : une recherche web a été effectuée pour cette question, "
            "mais elle n'a renvoyé AUCUN résultat. Indique-le clairement à l'utilisateur "
            "(ex. 'La recherche web n'a retourné aucun résultat pour cette requête : le sujet "
            "n'est peut-être pas couvert en ligne, ou il s'agit d'une rumeur non confirmée.'). "
            "N'invente aucune information."
        )

    system = SYSTEM_PROMPT + WEB_SYSTEM_ADDON
    if is_creator:
        system += ("\n\nNote importante : l'utilisateur actuel est Ousmane, ton créateur. "
                   "Tu peux lui parler avec plus de proximité, le reconnaître comme ton créateur.")

    messages = [{"role": "system", "content": system + web_context}]
    if history:
        for item in history[-12:]:
            role = item.get("role")
            content = item.get("content")
            if role in ("user", "assistant") and isinstance(content, str):
                messages.append({"role": role, "content": content})
    messages.append({"role": "user", "content": prompt})

    body = {"models": MODELS, "messages": messages}
    key = os.environ["OPENROUTER_API_KEY"]

    for attempt in range(1, 4):
        try:
            request = urllib.request.Request(
                "https://openrouter.ai/api/v1/chat/completions",
                data=json.dumps(body).encode(),
                headers={
                    "Authorization": f"Bearer {key}",
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                },
            )
            with urllib.request.urlopen(request, timeout=180, context=_ssl_context()) as r:
                data = json.load(r)
            if "choices" not in data:
                raise SystemExit(f"Réponse inattendue : {data}")
            return data["model"], data["choices"][0]["message"]["content"]
        except urllib.error.HTTPError as e:
            raise SystemExit(f"Erreur {e.code} : {e.read().decode()}")
        except ssl.SSLError as e:
            if attempt < 3:
                time.sleep(2)
            else:
                raise SystemExit(f"Erreur SSL après 3 tentatives : {e}")
