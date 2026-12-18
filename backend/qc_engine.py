def run_qc(scenes, profile):
    issues = []
    warnings = []
    seen = set()

    for i, s in enumerate(scenes, start=1):
        m = s.get("media")
        if not m:
            issues.append({"scene": i, "type": "missing_media", "severity": "critical"})
            continue

        key = f"{m.get('source')}::{m.get('id') or m.get('url')}"
        if key in seen:
            issues.append({
                "scene": i,
                "type": "duplicate_media",
                "severity": "critical",
                "media": key,
            })
        seen.add(key)

        if m.get("is_illustration"):
            warnings.append({
                "scene": i,
                "type": "illustration_fallback",
                "severity": "warning",
                "note": "Illustration technique générée, non photographique",
            })
        else:
            rel = m.get("relevance", {})
            if rel.get("score", 0) < 2:
                issues.append({
                    "scene": i,
                    "type": "off_topic_media",
                    "severity": "critical",
                    "score": rel.get("score"),
                })

        if not (s.get("narration") or "").strip():
            issues.append({"scene": i, "type": "missing_narration", "severity": "critical"})

    approved = not any(x["severity"] == "critical" for x in issues)
    needs_review = bool(warnings) or not approved

    return {
        "approved": approved,
        "needs_review": needs_review,
        "issues": issues,
        "warnings": warnings,
        "scenes_checked": len(scenes),
        "category": profile.get("category"),
    }
