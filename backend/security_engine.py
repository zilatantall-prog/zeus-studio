import re, ssl, urllib.request
from backend.ai_engine import ask_ai
from backend.report_engine import create_report
from backend.verification_engine import (
    factual_check_security, skeptical_audit, combine_verification
)


def _ssl_ctx():
    ctx = ssl.create_default_context()
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.maximum_version = ssl.TLSVersion.TLSv1_2
    if hasattr(ssl, "OP_IGNORE_UNEXPECTED_EOF"):
        ctx.options |= ssl.OP_IGNORE_UNEXPECTED_EOF
    return ctx


SECURITY_HEADERS = {
    "strict-transport-security": ("haute", "HSTS manquant", "Ajouter Strict-Transport-Security avec une durée >= 6 mois."),
    "content-security-policy": ("moyenne", "CSP manquante", "Définir une Content-Security-Policy restrictive."),
    "x-frame-options": ("moyenne", "Protection anti-clickjacking absente", "Ajouter X-Frame-Options: DENY ou SAMEORIGIN."),
    "x-content-type-options": ("basse", "X-Content-Type-Options manquant", "Ajouter X-Content-Type-Options: nosniff."),
    "referrer-policy": ("basse", "Referrer-Policy manquante", "Définir Referrer-Policy: strict-origin-when-cross-origin."),
}


def passive_web_audit(url):
    findings = []
    headers_dict = {}
    reachable = False
    status_code = 0
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "ZeusStudio-Audit/1.0"})
        with urllib.request.urlopen(req, timeout=15, context=_ssl_ctx()) as r:
            reachable = True
            headers_dict = {k.lower(): v for k, v in r.headers.items()}
            status_code = r.status
    except Exception as e:
        findings.append({
            "severity": "info", "title": "Accès impossible", "detail": str(e)[:200],
            "recommendation": "Vérifier l'URL ou les restrictions réseau."
        })
        return findings, {"reachable": False, "status": 0}, ""

    for h, (sev, title, rec) in SECURITY_HEADERS.items():
        if h not in headers_dict:
            findings.append({"severity": sev, "title": title, "detail": f"En-tête {h} absent.", "recommendation": rec})
        else:
            findings.append({"severity": "info", "title": f"{h} présent", "detail": headers_dict[h][:160], "recommendation": "OK"})

    srv = headers_dict.get("server", "")
    if srv:
        findings.append({"severity": "basse", "title": "En-tête Server exposé", "detail": srv[:120], "recommendation": "Masquer la version du serveur."})

    if not any(f["severity"] != "info" for f in findings):
        findings.append({"severity": "info", "title": "Aucun manque majeur détecté", "detail": "Les principaux en-têtes de sécurité sont présents.", "recommendation": "Continuer à surveiller."})

    raw = "\n".join(f"{k}: {v}" for k, v in headers_dict.items())
    return findings, {"reachable": True, "status": status_code}, raw


def run_security_task(prompt, history=None):
    p = (prompt or "").strip()
    url_match = re.search(r"(https?://[^\s]+|(?:[a-zA-Z0-9-]+\.)+[a-zA-Z]{2,}(?:/[^\s]*)?)", p)

    if url_match:
        url = url_match.group(0).rstrip(".,);")
        if not url.startswith("http"):
            url = "https://" + url
        findings, meta, raw = passive_web_audit(url)
        critical = sum(1 for f in findings if f["severity"] in ("critique", "haute"))
        total_real = sum(1 for f in findings if f["severity"] != "info")

        base_checks = [
            {"name": "cible_joignable", "ok": bool(meta["reachable"]), "detail": f"HTTP {meta['status']}" if meta["reachable"] else "Injoignable"},
            {"name": "analyse_effectuee", "ok": len(findings) > 0, "detail": f"{len(findings)} constats"},
        ]
        if any(f["title"] == "Accès impossible" for f in findings):
            base_checks.append({"name": "audit_complet", "ok": False, "detail": "Cible non joignable"})
        else:
            base_checks.append({"name": "audit_complet", "ok": bool(meta["reachable"]), "detail": "En-têtes analysés"})

        try:
            _, summary = ask_ai(
                f"Rédige en français un résumé professionnel court (3 à 5 phrases) de cet audit passif d'en-têtes HTTP pour {url}. Constats: {findings}"
            )
        except Exception:
            summary = f"Audit passif de {url}. {total_real} constat(s), {critical} de sévérité haute/critique."

        factual_errors = factual_check_security(findings, raw)
        skeptical = skeptical_audit(p, raw, summary + "\n\nConstats: " + str(findings)[:1500])
        verification = combine_verification(factual_errors, skeptical, base_checks)

        report = create_report(
            mode="securite",
            title=f"Audit passif — {url}",
            target=url,
            summary=summary,
            findings=findings,
            raw_logs=raw,
            verification=verification,
        )
        badge = {"verified": "Vérifiée", "needs_review": "À vérifier", "incoherent": "Incohérente"}.get(verification["status"], verification["status"])
        text = f"Audit passif terminé pour {url}. Vérification : {badge}.\n\n{summary}"
        return {"text": text, "report": report}

    try:
        _, answer = ask_ai(p, history)
    except Exception as e:
        answer = f"Impossible d'analyser la demande : {e}"

    findings = [{"severity": "info", "title": "Recommandations", "detail": answer[:1500], "recommendation": "Appliquer les bonnes pratiques."}]
    checks = [{"name": "reponse_non_vide", "ok": bool(answer and answer.strip()), "detail": f"{len(answer)} caractères"}]
    status = "verified" if answer and len(answer.strip()) > 20 else "needs_review"
    report = create_report(
        mode="securite",
        title=f"Conseil sécurité — {p[:40]}",
        target="non spécifié",
        summary=answer[:400],
        findings=findings,
        verification={"status": status, "checks": checks, "skeptical": {"score": 0.0, "fiable": False, "erreurs": []}},
    )
    return {"text": answer, "report": report}
