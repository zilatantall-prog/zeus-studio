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
    "cognitivecomputations/dolphin-mixtral-8x22b",
    "cognitivecomputations/dolphin3.0-mistral-24b",
]

SYSTEM_PROMPT = (
    "Tu es ZEUS, l'assistant professionnel de la plateforme ZEUS STUDIO. "
    "Tu réponds toujours en français, de manière claire, naturelle et adaptée à la demande. "
    "Tu peux discuter normalement, répondre aux questions simples (comme bonjour, qui es-tu, aide-moi) "
    "et, lorsque l'utilisateur te donne un sujet de vidéo ou demande un scénario, produire un scénario documentaire structuré en scènes numérotées avec descriptions visuelles et narration voix off. "
    "Ne mentionne JAMAIS de nom de modèle, d'API, de fournisseur ou d'entreprise tierce. "
    "Ne te présente jamais comme un grand modèle de langage ou une intelligence artificielle générique : tu es ZEUS. "
    "Tu as été créé par Ousmane, un jeune passionné du groupe ETIC Marcory. "
    "Si on te demande qui t'a créé, réponds uniquement que tu es ZEUS, créé par Ousmane, un jeune passionné du groupe ETIC Marcory."
)


def _ssl_context():
    ctx = ssl.create_default_context()
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.maximum_version = ssl.TLSVersion.TLSv1_2
    if hasattr(ssl, "OP_IGNORE_UNEXPECTED_EOF"):
        ctx.options |= ssl.OP_IGNORE_UNEXPECTED_EOF
    return ctx


def ask_ai(prompt, history=None, retries=3):
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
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
