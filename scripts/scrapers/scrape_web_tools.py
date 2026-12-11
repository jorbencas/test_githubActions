#!/usr/bin/env python3
"""
scrape_web_tools.py — Busca herramientas de desarrollo en internet (no solo listas fijas).

Fuentes:
  - GitHub Search API (topics y queries tipo sqlite, cli, homelab, hono, ...)
  - Awesome lists (raw README en GitHub)

NO toca files/ai_tools_pool.json ni el report: solo añade candidatos nuevos a
files/ai_tools_candidates.json (mismo pipeline que scrape_ai_tools → promote_to_pool).

Uso:
    python scripts/scrapers/scrape_web_tools.py
    python scripts/scrapers/scrape_web_tools.py --limit 20
"""
from __future__ import annotations

import argparse
import json
import logging
import re
import sys
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
CANDIDATES_PATH = ROOT / "files" / "ai_tools_candidates.json"
POOL_PATH = ROOT / "files" / "ai_tools_pool.json"
HISTORY_PATH = ROOT / "ai_tools_history.json"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; devjobs-scraper/1.0)",
    "Accept": "application/vnd.github+json",
}

# Seeds tipo "homo / sqlite / herramientas de día a día" — se rotan cada run
GITHUB_QUERIES = [
    "topic:sqlite stars:>800",
    "topic:cli stars:>500",
    "topic:developer-tools stars:>400",
    "topic:terminal stars:>500",
    "topic:homelab stars:>300",
    "topic:self-hosted stars:>800",
    "topic:database tools stars:>1000",
    "topic:command-line stars:>400",
    "topic:devtools stars:>400",
    "topic:awesome-list stars:>100",
    "hono in:name stars:>1500",
    "oh-my-zsh in:name stars:>10000",
    "homebrew in:name stars:>1000",
    "sqlite browser in:name stars:>500",
    "topic:web-framework stars:>2000",
    "topic:api tools stars:>300",
]

AWESOME_LISTS = [
    "https://raw.githubusercontent.com/sindresorhus/awesome/main/readme.md",
    "https://raw.githubusercontent.com/awesome-selfhosted/awesome-selfhosted/master/README.md",
    "https://raw.githubusercontent.com/balena-io/awesome-balena/master/README.md",
    "https://raw.githubusercontent.com/topics/developer-tools",  # fallback HTML no usado si falla
]

# Solo crudos markdown de listas (evitar HTML de topics)
AWESOME_LISTS = [
    u for u in AWESOME_LISTS if u.endswith(".md")
]

logger = logging.getLogger("scrape_web_tools")


def _setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        stream=sys.stdout,
    )


def _norm_url(url: str) -> str:
    return (url or "").strip().rstrip("/").lower()


def _norm_name(name: str) -> str:
    return re.sub(r"\s+", " ", (name or "").strip().lower())


def load_json(path: Path, default):
    if not path.exists():
        return default
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, type(default)) else default
    except Exception:
        return default


def save_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def fetch_github_repos(session: requests.Session, query: str, per_page: int = 8) -> list[dict]:
    url = "https://api.github.com/search/repositories"
    params = {"q": query, "sort": "stars", "order": "desc", "per_page": per_page}
    items: list[dict] = []
    try:
        resp = session.get(url, params=params, headers=HEADERS, timeout=20)
        if resp.status_code == 403:
            logger.warning("GitHub rate limit (403), se corta esta query")
            return items
        if resp.status_code != 200:
            logger.warning(f"GitHub Search HTTP {resp.status_code} q={query!r}")
            return items
        data = resp.json()
    except Exception as e:
        logger.error(f"GitHub error q={query!r}: {e}")
        return items

    for r in data.get("items", []) or []:
        html_url = r.get("html_url") or ""
        full_name = r.get("full_name") or ""
        desc = (r.get("description") or "").strip()
        if not html_url or not full_name or len(desc) < 30:
            continue
        topics = r.get("topics") or []
        items.append(
            {
                "titulo": full_name,
                "enlace": html_url,
                "descripcion": desc[:300],
                "lenguaje": r.get("language") or "",
                "estrellas": str(r.get("stargazers_count") or 0),
                "fuente": "GitHub Web",
                "tipo": "herramienta",
                "_topics": topics[:8],
                "_source_type": "github_web",
                "_query": query,
            }
        )
    logger.info(f"  gh {query!r}: {len(items)}")
    return items


def parse_awesome_links(markdown: str, limit: int = 15) -> list[dict]:
    """Extrae enlaces de listas awesome con descripción tras el guion."""
    items: list[dict] = []
    seen: set[str] = set()
    # patrón: - [Nombre](url) - descripción  |  * [Nombre](url) — desc
    pattern = re.compile(
        r"[*\-]\s*\[([^\]]{3,80})\]\((https?://[^)\s]+)\)\s*[-–—:]\s*(.{40,220})",
        re.MULTILINE,
    )
    for m in pattern.finditer(markdown or ""):
        name, url, desc = m.group(1).strip(), m.group(2).strip(), m.group(3).strip()
        key = _norm_url(url)
        if not key or key in seen:
            continue
        if any(x in url for x in ("twitter.com", "facebook.com", "linkedin.com", "youtube.com")):
            continue
        seen.add(key)
        # filtrar ruido de índice
        if name.lower() in ("contents", "table of contents", "license", "contributing"):
            continue
        items.append(
            {
                "titulo": name,
                "enlace": url.split("#")[0],
                "descripcion": re.sub(r"\s+", " ", desc)[:300],
                "lenguaje": "",
                "estrellas": "0",
                "fuente": "Awesome list",
                "tipo": "herramienta",
                "_source_type": "awesome_web",
            }
        )
        if len(items) >= limit:
            break
    return items


def fetch_awesome_list(session: requests.Session, url: str, limit: int = 12) -> list[dict]:
    try:
        resp = session.get(url, timeout=25, headers={"User-Agent": HEADERS["User-Agent"]})
        if resp.status_code != 200:
            logger.warning(f"Awesome HTTP {resp.status_code}: {url}")
            return []
        items = parse_awesome_links(resp.text, limit=limit)
        logger.info(f"  awesome {url.split('/')[-1]}: {len(items)}")
        return items
    except Exception as e:
        logger.error(f"Awesome error {url}: {e}")
        return []


def collect_known_names() -> set[str]:
    """Nombres ya en pool, candidatos o enviados (no duplicar)."""
    known: set[str] = set()

    def add_titles(items):
        for it in items or []:
            if not isinstance(it, dict):
                continue
            for key in ("tool", "titulo", "title"):
                n = _norm_name(str(it.get(key) or ""))
                if n:
                    known.add(n)
            u = _norm_url(str(it.get("url") or it.get("enlace") or ""))
            if u:
                known.add(u)

    add_titles(load_json(POOL_PATH, []))
    add_titles(load_json(CANDIDATES_PATH, []))
    hist = load_json(HISTORY_PATH, {})
    if isinstance(hist, dict):
        for t in hist.get("sent_titles") or []:
            n = _norm_name(str(t))
            if n:
                known.add(n)
        for t in hist.get("sent_urls") or []:
            u = _norm_url(str(t))
            if u:
                known.add(u)
    return known


def run(limit: int = 15) -> int:
    _setup_logging()
    logger.info("🌐 scrape_web_tools: búsqueda en internet de herramientas dev")

    known = collect_known_names()
    existing = load_json(CANDIDATES_PATH, [])
    if not isinstance(existing, list):
        existing = []
    existing_urls = {_norm_url(c.get("enlace", "")) for c in existing if isinstance(c, dict)}

    session = requests.Session()
    all_items: list[dict] = []

    # Rotar queries: barato y evita gastar el rate limit entero en lo mismo
    queries = list(GITHUB_QUERIES)
    # priorizar un poco las "de ejemplo" del usuario en cada run
    priority = [q for q in queries if "sqlite" in q or "hono" in q or "cli" in q]
    rest = [q for q in queries if q not in priority]
    ordered = priority + rest

    for q in ordered:
        all_items.extend(fetch_github_repos(session, q, per_page=6))
        time.sleep(1.2)  # respetar rate limit sin token

    for url in AWESOME_LISTS:
        all_items.extend(fetch_awesome_list(session, url, limit=10))
        time.sleep(0.5)

    # Dedup + filtro de ya conocidos
    truly_new: list[dict] = []
    seen_urls: set[str] = set()
    for item in all_items:
        url = _norm_url(item.get("enlace", ""))
        name = _norm_name(item.get("titulo", ""))
        if not url or url in seen_urls or url in existing_urls:
            continue
        if name in known or url in known:
            continue
        # require min description for promote_to_pool
        if len(item.get("descripcion", "")) < 40:
            continue
        seen_urls.add(url)
        truly_new.append(item)

    truly_new.sort(key=lambda x: int(x.get("estrellas") or 0), reverse=True)
    capped = truly_new[:limit]

    if not capped:
        logger.info("📭 Sin herramientas nuevas en internet esta ejecución.")
        return 0

    combined = capped + existing
    # no reventar el fichero: cap de candidatos
    combined = combined[:150]
    save_json(CANDIDATES_PATH, combined)
    logger.info(f"💾 {len(capped)} candidatos web nuevos → {CANDIDATES_PATH}")
    for it in capped[:8]:
        logger.info(f"   + {it['titulo']} ({it.get('estrellas', '?')}★) [{it['fuente']}]")
    return len(capped)


def main() -> None:
    parser = argparse.ArgumentParser(description="Busca herramientas dev en internet → candidatos")
    parser.add_argument("--limit", type=int, default=15, help="Máx. candidatos nuevos por run")
    args = parser.parse_args()
    run(limit=args.limit)


if __name__ == "__main__":
    main()
