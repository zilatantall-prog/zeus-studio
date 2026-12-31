import time
from ddgs import DDGS


def web_search(query, max_results=6, region="fr-fr", timelimit=None):
    """Recherche web via DuckDuckGo (ddgs). Retourne une liste de dicts {title, href, body}."""
    results = []
    try:
        with DDGS() as ddgs:
            raw = ddgs.text(
                query,
                region=region,
                safesearch="moderate",
                timelimit=timelimit,
                max_results=max_results,
            )
            for item in raw:
                results.append({
                    "title": item.get("title", ""),
                    "href": item.get("href", ""),
                    "body": (item.get("body", "") or "")[:400],
                })
    except Exception as e:
        print(f"[web_search] erreur : {e}")
    return results


def format_results_for_llm(results):
    """Met en forme les résultats pour les injecter dans le prompt."""
    if not results:
        return ""
    lines = []
    for i, r in enumerate(results, 1):
        lines.append(f"[{i}] {r['title']}\nURL: {r['href']}\nExtrait: {r['body']}")
    return "\n\n".join(lines)
