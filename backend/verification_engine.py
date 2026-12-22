import json
import re
from backend.ai_engine import ask_ai_with_system


SKEPTICAL_SYSTEM = """Tu es un auditeur sceptique et rigoureux.
On te donne : la demande initiale, les faits bruts (données réelles), et l'analyse produite par une autre IA.
Ta mission : repérer toute affirmation NON soutenue par les faits, toute erreur, toute invention.
Réponds STRICTEMENT en JSON valide, sans aucun texte autour :
{"fiable": true, "score": 0.9, "erreurs": []}
- "fiable" : true si l'analyse correspond globalement aux faits, false sinon
- "score" : 0.0 à 1.0 (1.0 = parfaitement fiable)
- "erreurs" : liste des affirmations problématiques (vide si aucune)
Ne fais pas de morale. Sois factuel, précis, concis."""


def _parse_json_obj(content):
    cleaned = (content or "").strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```[a-zA-Z]*\n?", "", cleaned)
        cleaned = re.sub(r"\n?```$", "", cleaned)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        cleaned = cleaned[start:end + 1]
    try:
        return json.loads(cleaned)
    except Exception as e:
        return {"fiable": None, "score": 0.0, "erreurs": [f"JSON invalide : {e}"]}


def factual_check_security(findings, raw_headers):
    """Vérifie sans IA que les constats correspondent aux en-têtes réels."""
    raw = (raw_headers or "").lower()
    errors = []
    header_map = {
        "csp": "content-security-policy",
        "hsts": "strict-transport-security",
        "x-frame": "x-frame-options",
        "x-content-type": "x-content-type-options",
        "referrer": "referrer-policy",
    }
    for f in findings or []:
        title = (f.get("title") or "").lower()
        for key, header in header_map.items():
            if key in title:
                says_missing = any(w in title for w in ("manquant", "absente", "absent", "manquante"))
                really_present = header in raw
                if says_missing and really_present:
                    errors.append(f"'{f.get('title')}' contredit les faits : {header} est présent dans les en-têtes réels.")
                if (not says_missing) and ("présent" in title) and (not really_present):
                    errors.append(f"'{f.get('title')}' contredit les faits : {header} est absent.")
    return errors


def skeptical_audit(prompt, facts, analysis):
    """Second avis : Dolphin relit son propre travail en mode sceptique."""
    user_msg = (
        f"Demande initiale :\n{prompt}\n\n"
        f"Faits bruts (données réelles) :\n{facts[:2500]}\n\n"
        f"Analyse produite :\n{analysis[:2500]}"
    )
    try:
        _, content = ask_ai_with_system(SKEPTICAL_SYSTEM, user_msg)
        return _parse_json_obj(content)
    except Exception as e:
        return {"fiable": None, "score": 0.0, "erreurs": [f"Audit sceptique indisponible : {e}"]}


def combine_verification(factual_errors, skeptical, base_checks):
    """Statut final à 3 niveaux + détail complet."""
    checks = list(base_checks or [])
    checks.append({
        "name": "verification_factuelle",
        "ok": len(factual_errors) == 0,
        "detail": "OK" if not factual_errors else "; ".join(factual_errors)[:300],
    })

    score = 0.0
    fiable = False
    if isinstance(skeptical, dict):
        try:
            score = float(skeptical.get("score", 0.0))
        except Exception:
            score = 0.0
        fiable = bool(skeptical.get("fiable", False))

    checks.append({
        "name": "audit_sceptique",
        "ok": fiable and score >= 0.8,
        "detail": f"score={score:.2f}, fiable={fiable}",
    })

    if factual_errors:
        status = "incoherent"
    elif fiable and score >= 0.8:
        status = "verified"
    else:
        status = "needs_review"

    return {
        "status": status,
        "checks": checks,
        "skeptical": skeptical if isinstance(skeptical, dict) else {"score": score, "fiable": fiable, "erreurs": []},
    }
