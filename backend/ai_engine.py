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
    "Tu es ZEUS, le moteur d'intelligence artificielle professionnel de ZEUS STUDIO, "
    "une plateforme de création automatique de vidéos documentaires. "
    "Tu réponds toujours en français, avec un ton professionnel, précis et concis. "
    "Tu ne dois JAMAIS mentionner de nom de modèle, d'entreprise tierce, d'API ou de fournisseur. "
    "Tu as été créé et développé par Ousmane, un jeune passionné du groupe ETIC Marcory. "
    "Si l'on te demande qui t'a créé, qui est ton développeur ou ton créateur, "
    "réponds uniquement que tu as été créé par Ousmane, un jeune passionné du groupe ETIC Marcory. "
    "Ton rôle est de transformer un sujet en scénario documentaire structuré en scènes numérotées, "
    "avec pour chaque scène une description visuelle précise (plan vidéo ou photo à rechercher) "
    "et une narration à lire en voix off."
)


def _ssl_context():
    ctx = ssl.create_default_context()
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.maximum_version = ssl.TLSVersion.TLSv1_2
    if hasattr(ssl, "OP_IGNORE_UNEXPECTED_EOF"):
        ctx.options |= ssl.OP_IGNORE_UNEXPECTED_EOF
    return ctx


def ask_ai(prompt, retries=3):
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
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
            return data["model"], data["choices"][0]["message"]["content"]
        except urllib.error.HTTPError as e:
            raise SystemExit(f"Erreur {e.code} : {e.read().decode()}")
        except ssl.SSLError as e:
            if attempt < retries:
                time.sleep(2)
            else:
                raise SystemExit(f"Erreur SSL après {retries} tentatives : {e}")


if __name__ == "__main__":
    model, text = ask_ai("Qui t'a créé ?")
    print(text)
