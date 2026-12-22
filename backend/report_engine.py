import json, uuid
from datetime import datetime, timezone
from pathlib import Path

STORAGE = Path(__file__).resolve().parent.parent / "storage"
REPORTS_DIR = STORAGE / "reports"
REPORTS_DIR.mkdir(parents=True, exist_ok=True)


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def create_report(mode, title, target, summary, findings, raw_logs="", verification=None):
    rid = uuid.uuid4().hex[:10]
    report = {
        "id": rid,
        "mode": mode,
        "title": title,
        "target": target,
        "summary": summary,
        "findings": findings or [],
        "raw_logs": raw_logs or "",
        "verification": verification or {"status": "needs_review", "checks": []},
        "created_at": _now(),
    }
    (REPORTS_DIR / f"{rid}.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return report


def list_reports(limit=30):
    files = sorted(REPORTS_DIR.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)[:limit]
    out = []
    for f in files:
        try:
            r = json.loads(f.read_text(encoding="utf-8"))
            out.append({
                "id": r["id"],
                "mode": r["mode"],
                "title": r["title"],
                "target": r.get("target", ""),
                "created_at": r.get("created_at", ""),
                "verification": r.get("verification", {}).get("status", "needs_review"),
                "findings_count": len(r.get("findings", [])),
            })
        except Exception:
            continue
    return out


def get_report(report_id):
    p = REPORTS_DIR / f"{report_id}.json"
    if not p.exists():
        return None
    return json.loads(p.read_text(encoding="utf-8"))
