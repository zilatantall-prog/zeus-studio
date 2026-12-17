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

def _ssl_context():
    """Contexte SSL qui force TLS 1.2 pour éviter les problèmes de PQC."""
    ctx = ssl.create_default_context()
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.maximum_version = ssl.TLSVersion.TLSv1_2  # <-- force TLS 1.2
    if hasattr(ssl, "OP_IGNORE_UNEXPECTED_EOF"):
        ctx.options |= ssl.OP_IGNORE_UNEXPECTED_EOF
    return ctx

def ask_ai(prompt, retries=3):
    message = {"role": "user", "content": prompt}
    body = {"models": MODELS, "messages": [message]}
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
                print(f"Erreur SSL (tentative {attempt}/{retries}), nouvelle tentative dans 2s...")
                time.sleep(2)
            else:
                raise SystemExit(f"Erreur SSL après {retries} tentatives : {e}")

if __name__ == "__main__":
    model, text = ask_ai(
        "En deux phrases, présente l'armée ivoirienne."
    )
    print("Modèle :", model)
    print(text)
