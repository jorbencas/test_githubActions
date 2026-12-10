#!/usr/bin/env python3
"""
scrape_ai_courses.py — Cursos gratuitos de IA scrapingados de internet.

Capas de descubrimiento:
  1. Catálogos de plataformas (Claude Academy, Class Central, HF, DLAI, fast.ai, edX…)
  2. Awesome lists de GitHub (cursos free curados)
  3. Discovery web: DuckDuckGo/Bing HTML → clasifica páginas como curso gratis de IA

Guarda/merge en files/ai_courses.json (dedup por URL, cap 200).

Uso:
    python scripts/scrapers/scrape_ai_courses.py
    python scripts/scrapers/scrape_ai_courses.py --dry-run
"""
from __future__ import annotations

import argparse
import json
import logging
import re
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from typing import Optional
from urllib.parse import parse_qs, quote_plus, unquote, urljoin, urlparse

import requests
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from utils.logging_setup import setup_logging

logger = setup_logging("ai_courses", "ai_courses.log", "logs")

SCRIPT_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = SCRIPT_DIR.parent
COURSES_PATH = ROOT_DIR / "files" / "ai_courses.json"
MAX_COURSES = 200
MAX_DISCOVERY_PAGES = 12
FETCH_TIMEOUT = 15

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "es-ES,es;q=0.9,en;q=0.8",
}

AI_KEYWORDS = (
    "artificial intelligence", "inteligencia artificial", "machine learning",
    "aprendizaje automático", "deep learning", "ia ", " ai ", "llm",
    "chatgpt", "claude", "prompt engineering", "neural network", "genai",
    "generative ai", "agentes de ia", "ai agents", "data science",
)
COURSE_KEYWORDS = (
    "course", "curso", "mooc", "class", "clase", "training", "formación",
    "learn", "aprender", "tutorial", "program", "bootcamp", "nanodegree",
    "specialization", "especialización", "lesson", "lección", "curriculum",
)
FREE_KEYWORDS = (
    "free", "gratis", "gratuito", "gratuita", "sin costo", "no cost",
    "audit", "auditar", "open course", "0$", "$0", "price: free",
    "accessible for free", "free of charge", "coste cero",
)
CERT_KEYWORDS = (
    "certificate", "certificado", "certification", "certificación",
    "credential", "badge", "completion badge", "digital badge",
    "shareable certificate", "course certificate",
)
SKIP_DOMAINS = (
    "duckduckgo.com", "bing.com", "google.com", "youtube.com/redirect",
    "facebook.com", "twitter.com", "x.com", "instagram.com", "tiktok.com",
    "pinterest.", "reddit.com", "quora.com", "amazon.", "udemy.com/course/search",
    "linkedin.com/pulse", "medium.com/tag",
)

DISCOVERY_QUERIES = (
    "free online AI course with certificate",
    "free machine learning course certificate online",
    "cursos gratis inteligencia artificial con certificado",
    "free generative AI course online",
    "free LLM course certificate",
    "cursos gratuitos IA con diploma",
    "free AI course for beginners online",
    "free deep learning course online certificate",
)

AWESOME_LISTS = (
    "https://raw.githubusercontent.com/barvhaim/awesome-ai-agents-free-courses/main/README.md",
    "https://raw.githubusercontent.com/luspr/awesome-ml-courses/master/README.md",
    "https://raw.githubusercontent.com/Jasonlee1995/awesome-ai-courses/main/README.md",
)

# Directorios / listados free de cursos en internet (scrape de hubs)
HUB_PAGES = (
    "https://www.simplilearn.com/skillup-free-online-courses/ai",
    "https://www.simplilearn.com/skillup-free-online-courses/",
    "https://www.mygreatlearning.com/ai/free-courses",
    "https://www.mygreatlearning.com/inteligencia-artificial/free-courses",
    "https://www.classcentral.com/subject/ai",
    "https://www.classcentral.com/subject/generative-ai",
    "https://www.classcentral.com/subject/machine-learning",
    "https://www.edx.org/learn/artificial-intelligence",
    "https://www.coursera.org/courses?query=artificial%20intelligence&price=Free",
    "https://www.intellipaat.com/academy/course/artificial-intelligence-free-course/",
    "https://www.intellipaat.com/academy/",
    "https://www.upgrad.com/blog/ai-free-online-course-with-certification/",
    "https://www.scaler.com/topics/best-online-free-artificial-intelligence-course-with-certificates/",
    "https://www.tutorialspoint.com/artificial_intelligence/index.htm",
    "https://aws.amazon.com/training/learning-paths/machine-learning/",
    "https://openlearning.mit.edu/",
    # Plataformas / certificaciones free o con track gratuito
    "https://cloud.google.com/learn/certification",
    "https://developers.google.com/training/certification/",
    "https://learn.microsoft.com/en-us/credentials/browse/",
    "https://learn.microsoft.com/en-us/training/browse/",
    "https://www.oracle.com/artificial-intelligence/",
    "https://www.eduonix.com/free-online-courses",
    "https://www.alison.com/tag/artificial-intelligence",
    "https://developer.ibm.com/courses/",
    "https://skillsbuild.org/learning-catalog",
)

SEARCH_URLS = (
    # (nombre, url) — catálogos con filtro free cuando aplica
    (
        "Class Central free AI",
        "https://www.classcentral.com/search?q=artificial+intelligence&price=Free",
    ),
    (
        "Class Central free ML",
        "https://www.classcentral.com/search?q=machine+learning&price=Free",
    ),
    (
        "edX free AI",
        "https://www.edx.org/search?q=artificial+intelligence&price=Free",
    ),
    (
        "edX free ML",
        "https://www.edx.org/search?q=machine+learning&price=Free",
    ),
)


def fetch_html(url: str, timeout: int = FETCH_TIMEOUT) -> Optional[str]:
    try:
        resp = requests.get(url, headers=HEADERS, timeout=timeout, allow_redirects=True)
        if resp.status_code != 200:
            logger.warning(f"HTTP {resp.status_code}: {url}")
            return None
        ctype = (resp.headers.get("Content-Type") or "").lower()
        if "html" not in ctype and "text" not in ctype and ctype:
            return None
        return resp.text
    except Exception as e:
        logger.warning(f"fetch fail {url}: {type(e).__name__}: {e}")
        return None


def make_course(
    titulo: str,
    enlace: str,
    fuente: str,
    descripcion: str = "",
    certificado: bool = False,
    tipo_cert: str = "none",
    gratis: bool = True,
    source_type: str = "platform",
) -> Optional[dict]:
    titulo = clean_text(titulo)
    enlace = (enlace or "").strip()
    if not titulo or not enlace or len(titulo) < 4:
        return None
    if not enlace.startswith("http"):
        return None
    if any(s in enlace.lower() for s in SKIP_DOMAINS):
        return None
    return {
        "titulo": titulo[:160],
        "enlace": enlace,
        "descripcion": clean_text(descripcion)[:300],
        "fuente": fuente,
        "certificado": bool(certificado),
        "tipo_cert": tipo_cert if certificado else "none",
        "gratis": bool(gratis),
        "_source_type": source_type,
        "ts": datetime.now().isoformat(timespec="seconds"),
    }


def clean_text(value: str) -> str:
    if not value:
        return ""
    # normalizar mojibake frecuente de HTML mal codificado
    for bad, good in (
        ("Â·", "·"), ("Â ", " "), ("Ã¡", "á"), ("Ã©", "é"),
        ("Ã­", "í"), ("Ã³", "ó"), ("Ãº", "ú"), ("Ã±", "ñ"),
        ("â€™", "'"), ("â€œ", '"'), ("â€\x9d", '"'),
    ):
        value = value.replace(bad, good)
    text = re.sub(r"\s+", " ", value)
    text = text.replace("\u00a0", " ").strip()
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text)
    text = text.replace("Â", "").strip()
    return text


def detect_cert(text: str) -> tuple[bool, str]:
    low = (text or "").lower()
    if any(k in low for k in ("completion badge", "digital badge", "badge")):
        return True, "badge"
    if any(k in low for k in ("certificate", "certificado", "certification", "certificación")):
        return True, "cert"
    return False, "none"


def looks_like_free(text: str) -> bool:
    low = (text or "").lower()
    return any(k in low for k in FREE_KEYWORDS)


def looks_like_course(text: str) -> bool:
    low = (text or "").lower()
    return any(k in low for k in COURSE_KEYWORDS)


def looks_like_ai(text: str) -> bool:
    low = f" { (text or '').lower() } "
    return any(k in low for k in AI_KEYWORDS)


def normalize_url(url: str) -> str:
    text = (url or "").strip().lower()
    text = re.sub(r"^https?://(www\.)?", "", text)
    text = text.split("#", 1)[0].split("?", 1)[0]
    return text.rstrip("/")


def decode_ddg_url(href: str) -> str:
    if not href:
        return ""
    if "uddg=" in href:
        try:
            q = parse_qs(urlparse(href).query)
            return unquote(q.get("uddg", [""])[0])
        except Exception:
            return ""
    return href


# ── Catálogos de plataformas ──────────────────────────────────────────────────

def scrape_claude_academy() -> list[dict]:
    html = fetch_html("https://academy.claude.com/courses")
    if not html:
        return []
    soup = BeautifulSoup(html, "html.parser")
    items = []
    seen = set()
    for a in soup.select('a[href*="/courses/"]'):
        href = a.get("href", "")
        if not href or href in seen:
            continue
        seen.add(href)
        text = a.get_text(" ", strip=True)
        if not text or len(text) < 5:
            continue
        # "Claude 101 · 13 lessons · Completion badge ..."
        title = re.split(r"[·•|·]", text)[0].strip()
        title = clean_text(title)
        if not title:
            title = clean_text(text)[:80]
        cert, tipo = detect_cert(text)
        if not cert:
            cert, tipo = True, "badge"
        url = urljoin("https://academy.claude.com", href)
        course = make_course(
            title, url, "Claude Academy",
            descripcion=text[:200],
            certificado=cert, tipo_cert=tipo,
            gratis=True, source_type="claude_academy",
        )
        if course:
            items.append(course)
    logger.info(f"🎓 Claude Academy: {len(items)} cursos")
    return items


def _parse_class_central_listing(html: str, fuente: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    items = []
    seen = set()
    nodes = soup.select("[class*=course-list-course], [class*=catalog-pinned], li.course-list li")
    if not nodes:
        nodes = soup.select('a[href*="/course/"]')
        hrefs = []
        for a in nodes:
            hrefs.append(a)
        nodes = hrefs
    for node in nodes:
        if node.name == "a":
            a = node
            container_text = node.get_text(" ", strip=True)
            href = a.get("href", "")
        else:
            a = node.select_one('a[href*="/course/"]')
            if not a:
                continue
            href = a.get("href", "")
            container_text = node.get_text(" ", strip=True)
        if not href or href in seen:
            continue
        seen.add(href)
        title = _title_from_cc_text(container_text)
        if not title:
            title = clean_text(a.get_text(" ", strip=True))[:120]
        cert, tipo = detect_cert(container_text)
        # Search con price=Free → gratis; si el listado dice paid, descartar
        gratis = not re.search(r"\b paid \b|\$[1-9]", f" {container_text.lower()} ")
        if not looks_like_ai(container_text) and not looks_like_ai(title):
            continue
        url = urljoin("https://www.classcentral.com", href.split("?")[0])
        course = make_course(
            title, url, fuente,
            descripcion=container_text[:250],
            certificado=cert, tipo_cert=tipo,
            gratis=gratis, source_type="class_central",
        )
        if course and course["gratis"]:
            items.append(course)
    return items


def _title_from_cc_text(text: str) -> str:
    t = clean_text(text)
    t = re.sub(
        r"^(Career Certificate|Certificate|Free Certificate|Paid|Free)\s+",
        "",
        t,
        flags=re.I,
    )
    # corta en ratings / provider
    t = re.split(r"\s+\d+\s+ratings|\s+at\s+[A-Z]|\s+Learn\s+", t, maxsplit=1)[0]
    return t.strip()[:140]


def scrape_class_central() -> list[dict]:
    items = []
    for fuente, url in SEARCH_URLS:
        if "classcentral" not in url:
            continue
        html = fetch_html(url)
        if not html:
            continue
        batch = _parse_class_central_listing(html, "Class Central")
        items.extend(batch)
        logger.info(f"🎓 Class Central ({url.split('q=')[-1][:30]}): {len(batch)}")
    return items


def scrape_edx() -> list[dict]:
    items = []
    for fuente, url in SEARCH_URLS:
        if "edx.org" not in url:
            continue
        html = fetch_html(url)
        if not html:
            continue
        soup = BeautifulSoup(html, "html.parser")
        seen = set()
        for a in soup.select('a[href*="/learn/"]'):
            href = a.get("href", "")
            if not href or href in seen:
                continue
            # enlaces de curso: /learn/<subject>/<slug>
            path = urlparse(href).path
            if path.count("/") < 3:
                continue
            seen.add(href)
            text = a.get_text(" ", strip=True)
            if not text or len(text) < 8:
                continue
            # "Course AI for Everyone: Master the Basics IBM 4 weeks..."
            title = re.sub(
                r"^(Course|Program|MicroBachelors|Professional Certificate|Curso)\s+",
                "",
                text,
                flags=re.I,
            )
            # cortar en provider/duración: "Harvard University 8 weeks..."
            title = re.split(
                r"\s+\b(?:\d+\s+(?:weeks?|hours?|months?)\b|"
                r"Beginner|Intermediate|Advanced|"
                r"Nivel\b|Parte de\b|Self-Paced|Instructor[- ]Led)",
                title,
                maxsplit=1,
                flags=re.I,
            )[0]
            # si aún queda provider conocido al final, cortar
            title = re.split(
                r"\s+(?:Harvard University|IBM|Google Cloud|Google|Microsoft|"
                r"University of|Stanford|MIT|DeepLearning\.AI|Coursera)\b",
                title,
                maxsplit=1,
                flags=re.I,
            )[0]
            title = clean_text(title)
            if not looks_like_ai(title) and not looks_like_ai(text):
                continue
            cert, tipo = detect_cert(text)
            url_clean = urljoin("https://www.edx.org", href.split("?")[0])
            course = make_course(
                title, url_clean, "edX",
                descripcion=text[:250],
                certificado=cert, tipo_cert=tipo if cert else "cert",
                gratis=True, source_type="edx",
            )
            if course:
                # edX free search: confiar en gratis; cert por defecto si no hay señal
                if not course["certificado"]:
                    course["certificado"] = True
                    course["tipo_cert"] = "cert"
                items.append(course)
        logger.info(f"🎓 edX: {len(items)}")
    return items


def scrape_huggingface() -> list[dict]:
    html = fetch_html("https://huggingface.co/learn")
    if not html:
        return []
    soup = BeautifulSoup(html, "html.parser")
    items = []
    seen = set()
    for a in soup.select('a[href*="/learn/"]'):
        href = a.get("href", "")
        if not href or href in seen:
            continue
        seen.add(href)
        text = a.get_text(" ", strip=True)
        if not text or len(text) < 5:
            continue
        url = urljoin("https://huggingface.co", href.split("?")[0])
        if url.rstrip("/") == "https://huggingface.co/learn":
            continue
        title = text.split("\n")[0][:120]
        course = make_course(
            title, url, "Hugging Face",
            descripcion=text[:250],
            certificado=False, tipo_cert="none",
            gratis=True, source_type="huggingface",
        )
        if course:
            items.append(course)
    logger.info(f"🎓 Hugging Face: {len(items)}")
    return items


def scrape_deeplearning_ai() -> list[dict]:
    html = fetch_html("https://www.deeplearning.ai/courses/")
    if not html:
        return []
    soup = BeautifulSoup(html, "html.parser")
    items = []
    seen = set()
    for a in soup.select('a[href*="/courses/"]'):
        href = a.get("href", "")
        if not href or href in seen or href.endswith("/lesson"):
            continue
        seen.add(href)
        url = urljoin("https://www.deeplearning.ai", href.split("?")[0])
        text = a.get_text(" ", strip=True)
        title = clean_text(text) if text else href.rstrip("/").split("/")[-1].replace("-", " ").title()
        if not title or title.lower() == "course":
            # intentar del slug
            title = href.rstrip("/").split("/")[-1].replace("-", " ").title()
        # contexto del padre para descripción
        desc = ""
        parent = a.find_parent(["article", "li", "div"])
        if parent:
            desc = parent.get_text(" ", strip=True)[:250]
        cert, tipo = detect_cert(desc or text)
        course = make_course(
            title, url, "DeepLearning.AI",
            descripcion=desc or text[:200],
            certificado=cert, tipo_cert=tipo,
            gratis=True, source_type="deeplearning_ai",
        )
        if course:
            items.append(course)
    logger.info(f"🎓 DeepLearning.AI: {len(items)}")
    return items


def scrape_fastai() -> list[dict]:
    html = fetch_html("https://course.fast.ai/")
    if not html:
        return []
    soup = BeautifulSoup(html, "html.parser")
    title_tag = soup.find("title")
    h1 = soup.find("h1")
    title = clean_text((h1.get_text(strip=True) if h1 else "") or (title_tag.get_text(strip=True) if title_tag else ""))
    desc = ""
    meta = soup.find("meta", attrs={"name": "description"})
    if meta and meta.get("content"):
        desc = meta["content"]
    if not desc:
        p = soup.find("p")
        desc = p.get_text(strip=True) if p else ""
    course = make_course(
        title or "Practical Deep Learning for Coders (fast.ai)",
        "https://course.fast.ai/",
        "fast.ai",
        descripcion=desc,
        certificado=False, tipo_cert="none",
        gratis=True, source_type="fastai",
    )
    items = [course] if course else []
    logger.info(f"🎓 fast.ai: {len(items)}")
    return items


# ── Oracle MyLearn (mylearn.oracle.com) ───────────────────────────────────────

ORACLE_KEYWORDS = (
    "agentic ai",
    "artificial intelligence",
    "machine learning",
    "generative ai",
    "AI foundations",
    "OCI AI",
    "AI Agent",
    "free AI",
)


def _oracle_guest_token(session: requests.Session) -> str:
    """Token JWT de huésped vía /api/authorization/login/guest (redirect access_t)."""
    resp = session.get(
        "https://mylearn.oracle.com/api/authorization/login/guest",
        params={"url": "https://mylearn.oracle.com/"},
        headers=HEADERS,
        timeout=20,
        allow_redirects=False,
    )
    loc = resp.headers.get("Location") or resp.headers.get("location") or ""
    m = re.search(r"access_t=([^&]+)", loc)
    if not m:
        # seguir redirects por si el token va en la página
        resp2 = session.get(
            "https://mylearn.oracle.com/",
            headers=HEADERS,
            timeout=20,
        )
        m = re.search(r"access_t=([^&\"']+)", resp2.text or "")
        if not m:
            return ""
    return unquote(m.group(1))


def _oracle_slugify(name: str) -> str:
    s = (name or "").lower()
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return s.strip("-")


def _oracle_is_free(src: dict) -> bool:
    tags = src.get("dl.item.tags") or []
    if isinstance(tags, str):
        tags = [tags]
    tags_l = [str(t).lower() for t in tags]
    if any("#free" in t or t == "free" for t in tags_l):
        return True
    if any("#paid" in t for t in tags_l):
        return False
    free = src.get("dl.item.is_free")
    return free in (1, "1", True)


def _oracle_is_ai(src: dict) -> bool:
    blob = " ".join(
        str(src.get(k) or "")
        for k in (
            "dl.item.name",
            "dl.item.description",
            "dl.item.product",
            "dl.item.mergedProd",
            "dl.pillar_names",
        )
    )
    return looks_like_ai(blob) or bool(re.search(r"\bOCI\b|\bAI\b", blob))


def parse_oracle_search(payload: dict) -> list[dict]:
    """Parsea la respuesta de /api/eml-content/search de Oracle MyLearn."""
    items: list[dict] = []
    hits = (payload or {}).get("hits", {}).get("hits", [])
    for hit in hits:
        src = hit.get("_source") or {}
        if not _oracle_is_free(src):
            continue
        if not _oracle_is_ai(src):
            continue
        name = clean_text(str(src.get("dl.item.name") or ""))
        if not name or len(name) < 5:
            continue
        item_id = src.get("dl.item.id")
        if not item_id:
            continue
        typ = str(src.get("dl.item.type") or src.get("dl.item.legacyType") or "")
        path = "learning-path" if "path" in typ.lower() else "course"
        slug = _oracle_slugify(name)
        url = f"https://mylearn.oracle.com/ou/{path}/{slug}/{item_id}"
        desc = clean_text(str(src.get("dl.item.description") or ""))[:300]
        badge = bool(src.get("dl.item.badgeId"))
        tags = src.get("dl.item.tags") or []
        if isinstance(tags, str):
            tags = [tags]
        has_cert_tag = any("cert" in str(t).lower() for t in tags)
        cert = badge or has_cert_tag
        tipo = "cert" if cert else "none"
        course = make_course(
            name,
            url,
            "Oracle MyLearn",
            descripcion=desc or f"Oracle {typ}".strip(),
            certificado=cert,
            tipo_cert=tipo,
            gratis=True,
            source_type="oracle_mylearn",
        )
        if course:
            items.append(course)
    return items


def scrape_oracle_mylearn() -> list[dict]:
    """Cursos/learning paths GRATUITOS de Oracle MyLearn (API con token guest)."""
    session = requests.Session()
    session.headers.update(HEADERS)
    token = _oracle_guest_token(session)
    if not token:
        logger.warning("⚠️ Oracle MyLearn: sin token guest")
        return []
    items: list[dict] = []
    for kw in ORACLE_KEYWORDS:
        try:
            resp = session.get(
                "https://mylearn.oracle.com/api/eml-content/search",
                params={"keyword": kw, "size": 50},
                headers={**HEADERS, "Authorization": f"Bearer {token}", "Accept": "application/json"},
                timeout=25,
            )
            if resp.status_code != 200:
                logger.warning(f"Oracle search HTTP {resp.status_code} kw={kw!r}")
                continue
            batch = parse_oracle_search(resp.json())
            items.extend(batch)
            logger.info(f"  oracle kw={kw!r}: {len(batch)} free AI")
        except Exception as e:
            logger.warning(f"Oracle search fail kw={kw!r}: {type(e).__name__}: {e}")
        # pausa breve entre keywords
    logger.info(f"🎓 Oracle MyLearn: {len(items)} (antes dedup {len(dedup_courses(items))})")
    return dedup_courses(items)


def scrape_ms_learn() -> list[dict]:
    """Browse de Microsoft Learn: paths/módulos gratuitos con badge."""
    html = fetch_html("https://learn.microsoft.com/en-us/training/browse/")
    if not html:
        return []
    soup = BeautifulSoup(html, "html.parser")
    items = []
    seen = set()
    for a in soup.select('a[href*="/training/"]'):
        href = a.get("href", "")
        text = a.get_text(" ", strip=True)
        if not href or not text or len(text) < 6:
            continue
        if not re.search(r"/(paths|modules)/", href):
            continue
        url = urljoin("https://learn.microsoft.com", href.split("?")[0])
        if url in seen:
            continue
        seen.add(url)
        blob = f"{text} {url}".lower()
        if not (looks_like_ai(blob) or "ai" in href or "ml" in href or "machine-learning" in href):
            continue
        course = make_course(
            text, url, "Microsoft Learn",
            descripcion=text,
            certificado=True, tipo_cert="badge",
            gratis=True, source_type="ms_learn",
        )
        if course:
            items.append(course)
    logger.info(f"🎓 Microsoft Learn: {len(items)}")
    return items


# ── Awesome lists (GitHub raw) ────────────────────────────────────────────────

_MD_LINK_RE = re.compile(r"\[([^\]]{4,120})\]\((https?://[^)\s]+)\)")
_BARE_URL_RE = re.compile(r"https?://[^\s)\]>\"']{10,200}")
_YT_MARKERS = ("youtube.com", "youtu.be", "twitter.com", "x.com")
_COURSE_SITE_RE = re.compile(
    r"\*\*(?:Course site|Course URL|Website|Enlace|Web)\**:\s*(https?://[^\s)\]>\"']+)",
    re.I,
)


def _awesome_pairs(markdown: str) -> list[tuple[str, str]]:
    """Extrae (titulo, url) de markdown: links, Course site: y bare URLs."""
    pairs: list[tuple[str, str]] = []
    seen: set[str] = set()

    def add(title: str, url: str) -> None:
        url = url.strip().rstrip(".,;)")
        if not url.startswith("http"):
            return
        if any(m in url.lower() for m in _YT_MARKERS):
            return
        if url in seen:
            return
        seen.add(url)
        pairs.append((clean_text(title) or url, url))

    for title, url in _MD_LINK_RE.findall(markdown):
        add(title, url)
    # líneas tipo: - **Course site:** https://...
    for line in markdown.splitlines():
        m = _COURSE_SITE_RE.search(line)
        if m:
            url = m.group(1)
            # título = primer link markdown o texto antes de **
            tmatch = _MD_LINK_RE.search(line)
            title = tmatch.group(1) if tmatch else line.split("*")[0] or url
            add(title, url)
    for url in _BARE_URL_RE.findall(markdown):
        if any(x in url.lower() for x in ("raw.githubusercontent", "github.com", "awesome.re", "img.shields")):
            continue
        # título: línea del markdown que contiene la URL
        title = url
        for line in markdown.splitlines():
            if url in line:
                # "- **UC Berkeley - LLM Agents MOOC** ... Course site: url"
                tmatch = _MD_LINK_RE.search(line)
                if tmatch:
                    title = tmatch.group(1)
                else:
                    # texto entre ** ** o antes de Course site
                    bm = re.search(r"\*\*([^*]{4,120})\*\*", line)
                    if bm:
                        title = bm.group(1)
                    else:
                        cleaned = re.sub(r"https?://\S+", "", line)
                        cleaned = re.sub(r"[*#\-|]+", " ", cleaned).strip()
                        if len(cleaned) >= 8:
                            title = cleaned
                break
        add(title, url)
    return pairs


def scrape_awesome_lists() -> list[dict]:
    items = []
    for list_url in AWESOME_LISTS:
        html = fetch_html(list_url)
        if not html:
            continue
        pairs = _awesome_pairs(html)
        kept = 0
        for title, url in pairs:
            if not looks_like_ai(title) and not looks_like_course(title):
                # las listas ya son de cursos IA; aceptar si URL parece course/learn
                if not re.search(r"course|learn|mooc|class", url, re.I):
                    continue
            course = make_course(
                title, url, "Awesome list",
                descripcion=f"Lista curada: {urlparse(list_url).path.split('/')[-1]}",
                certificado=False, tipo_cert="none",
                gratis=True, source_type="awesome_list",
            )
            if course:
                items.append(course)
                kept += 1
        logger.info(f"🎓 Awesome {list_url.split('/')[-1]}: {kept} cursos")
    items.extend(_discover_github_awesome())
    return items


def _discover_github_awesome() -> list[dict]:
    items = []
    try:
        resp = requests.get(
            "https://api.github.com/search/repositories",
            params={
                "q": "awesome free AI courses in:name,description",
                "sort": "stars",
                "order": "desc",
                "per_page": 5,
            },
            headers={**HEADERS, "Accept": "application/vnd.github.v3+json"},
            timeout=15,
        )
        if resp.status_code != 200:
            return []
        data = resp.json()
    except Exception as e:
        logger.warning(f"GitHub search awesome: {e}")
        return []
    for repo in data.get("items", [])[:5]:
        full = repo.get("full_name", "")
        branch = repo.get("default_branch", "main")
        desc = repo.get("description") or ""
        if not looks_like_ai(desc) and "course" not in desc.lower() and "free" not in desc.lower():
            continue
        raw = f"https://raw.githubusercontent.com/{full}/{branch}/README.md"
        html = fetch_html(raw)
        if not html:
            continue
        count = 0
        for title, url in _awesome_pairs(html):
            course = make_course(
                title, url, f"GitHub:{full}",
                descripcion=desc[:200],
                certificado=False, tipo_cert="none",
                gratis=True, source_type="awesome_list",
            )
            if course:
                items.append(course)
                count += 1
            if count >= 15:
                break
        logger.info(f"🎓 Awesome repo {full}: {count}")
    return items


# ── Discovery en internet (hubs + buscadores HTML) ────────────────────────────

def _hub_course_links(hub_url: str) -> list[tuple[str, str]]:
    """Extrae enlaces tipo curso desde un directorio/listado free."""
    html = fetch_html(hub_url)
    if not html:
        return []
    soup = BeautifulSoup(html, "html.parser")
    host = urlparse(hub_url).netloc.replace("www.", "")
    pairs: list[tuple[str, str]] = []
    seen: set[str] = set()
    for a in soup.select("a[href]"):
        href = a.get("href", "")
        text = clean_text(a.get_text(" ", strip=True))
        if not href or not text or len(text) < 6:
            continue
        if href.startswith(("#", "javascript:", "mailto:")):
            continue
        full = urljoin(hub_url, href).split("#")[0]
        if full in seen:
            continue
        low_href = full.lower()
        low_text = text.lower()
        # patrones de URL de curso
        url_hit = bool(
            re.search(
                r"/(course|courses|learn|training|academy|class|mooc|path|program)s?/",
                low_href,
            )
            or re.search(r"free[-_].*course|course.*free|-course-", low_href)
        )
        text_hit = bool(
            re.search(r"\bcourse\b|\bcurso\b|\btraining\b|\benroll\b|\blearning path\b", low_text)
            and re.search(r"\bai\b|artificial|inteligencia|machine learning|deep learning|llm|gen ?ai|prompt|neural|chatgpt|claude|data science", low_text + " " + low_href)
        )
        if not (url_hit or text_hit):
            continue
        # filtrar nav corporativa genérica
        if low_text in ("all courses", "free courses", "courses", "log in", "sign up", "for business"):
            continue
        if any(x in low_href for x in ("facebook", "twitter", "instagram", "linkedin", "youtube.com/redirect")):
            continue
        seen.add(full)
        pairs.append((text[:160], full))
    logger.info(f"  hub {host}: {len(pairs)} enlaces candidatos")
    return pairs


def _classify_page(url: str, hub_free: bool = False) -> Optional[dict]:
    """Descarga una URL candidata y decide si es un curso gratis de IA."""
    html = fetch_html(url, timeout=12)
    if not html:
        return None
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "nav", "footer", "noscript"]):
        tag.decompose()
    title = ""
    if soup.title and soup.title.string:
        title = clean_text(soup.title.string)
    h1 = soup.find("h1")
    if h1:
        title = clean_text(h1.get_text(strip=True)) or title
    meta = soup.find("meta", attrs={"name": "description"})
    desc = meta["content"] if meta and meta.get("content") else ""
    text = clean_text(soup.get_text(" ", strip=True))[:6000]
    blob = f"{title} {desc} {text[:2000]} {url}"
    if not looks_like_ai(blob):
        return None
    if not looks_like_course(blob):
        return None
    # gratis: en hubs free asumimos free; si la página dice paid explícito, descartar
    low = blob.lower()
    if re.search(r"\bonly \$[1-9]|\bpaid course\b|\bprice: \$[1-9]", low) and not looks_like_free(blob):
        return None
    if not hub_free and not looks_like_free(blob):
        return None
    cert, tipo = detect_cert(blob)
    host = urlparse(url).netloc.replace("www.", "")
    course = make_course(
        title or host,
        url,
        host,
        descripcion=(desc or text[:200]),
        certificado=cert, tipo_cert=tipo,
        gratis=True,
        source_type="hub" if hub_free else "discovery",
    )
    return course


def _ddg_results(query: str) -> list[str]:
    urls: list[str] = []
    for base in (
        f"https://html.duckduckgo.com/html/?q={quote_plus(query)}",
        f"https://lite.duckduckgo.com/lite/?q={quote_plus(query)}",
    ):
        html = fetch_html(base)
        if not html or "result__a" not in html and "result-link" not in html:
            continue
        soup = BeautifulSoup(html, "html.parser")
        for a in soup.select("a.result__a, a.result-link, h3 a"):
            href = a.get("href", "")
            if "uddg=" in href or "duckduckgo.com" in href:
                href = decode_ddg_url(href)
            if not href.startswith("http"):
                continue
            if any(s in href.lower() for s in SKIP_DOMAINS):
                continue
            if href not in urls:
                urls.append(href)
        if urls:
            break
    return urls


def _bing_results(query: str) -> list[str]:
    urls: list[str] = []
    html = fetch_html(f"https://www.bing.com/search?q={quote_plus(query)}&count=15")
    if not html:
        return urls
    soup = BeautifulSoup(html, "html.parser")
    for a in soup.select("li.b_algo h2 a"):
        href = a.get("href", "")
        if href.startswith("http") and not any(s in href.lower() for s in SKIP_DOMAINS):
            if href not in urls:
                urls.append(href)
    return urls


def _search_candidates() -> list[str]:
    """Best-effort: buscadores HTML (pueden fallar por anti-bot; hubs son la base)."""
    urls: list[str] = []
    for q in DISCOVERY_QUERIES[:4]:
        for u in _ddg_results(q) + _bing_results(q):
            if u not in urls:
                urls.append(u)
        if len(urls) >= MAX_DISCOVERY_PAGES:
            break
    return urls


def discover_web() -> list[dict]:
    """Capa 3: hubs/directorios free + (best-effort) buscadores + clasificación."""
    hub_pairs: list[tuple[str, str, str]] = []  # title, url, hub
    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = {pool.submit(_hub_course_links, hub): hub for hub in HUB_PAGES}
        for fut in as_completed(futures):
            hub = futures[fut]
            try:
                for title, url in fut.result():
                    hub_pairs.append((title, url, hub))
            except Exception as e:
                logger.warning(f"hub fail {hub}: {e}")

    # candidatos desde hubs: priorizar paths de curso, limitar fetch de detalle
    hub_urls: list[tuple[str, str]] = []
    seen_hub: set[str] = set()
    for title, url, hub in hub_pairs:
        key = normalize_url(url)
        if not key or key in seen_hub:
            continue
        seen_hub.add(key)
        hub_urls.append((title, url))

    # buscar en internet (puede añadir URLs fuera de hubs)
    search_urls = _search_candidates()
    # combinar: hubs primero (más fiables)
    combined: list[tuple[str, str, bool]] = [
        (t, u, True) for t, u in hub_urls[: MAX_DISCOVERY_PAGES * 2]
    ]
    for u in search_urls[:MAX_DISCOVERY_PAGES]:
        if normalize_url(u) not in {normalize_url(c[1]) for c in combined}:
            combined.append((u, u, False))

    # puntuar para fetch de detalle: preferir URLs que parecen página de curso
    def score(item: tuple[str, str, bool]) -> int:
        title, url, hub_free = item
        low = f"{title} {url}".lower()
        s = 0
        if hub_free:
            s += 2
        if re.search(r"/course|/learn|/academy|/training", low):
            s += 3
        if re.search(r"free|gratis", low):
            s += 2
        if re.search(r"blog|/blog/|listicle|best-", low):
            s -= 2  # listicles: los links suelen ser de terceros
        if re.search(r"signup|login|pricing|plans?", low):
            s -= 3
        return s

    combined.sort(key=score, reverse=True)
    to_fetch = combined[:MAX_DISCOVERY_PAGES]

    items: list[dict] = []
    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = {
            pool.submit(_classify_page, url, hub_free): (title, url)
            for title, url, hub_free in to_fetch
        }
        for fut in as_completed(futures):
            course = fut.result()
            if course:
                items.append(course)

    # Si el fetch de detalle falló, aún así dar de alta el enlace del hub
    # cuando el texto del ancla parece curso gratis de IA (título razonable).
    bad_title = re.compile(
        r"^(results? for|all |go beyond|obtén un cert|obten un cert|"
        r"free courses$|courses$|log in|sign up|enroll now$|"
        r"ai resume builder|career paths?$)",
        re.I,
    )
    fetched_keys = {normalize_url(c["enlace"]) for c in items}
    for title, url in hub_urls[: MAX_DISCOVERY_PAGES * 2]:
        if normalize_url(url) in fetched_keys:
            continue
        if len(title) < 10 or bad_title.match(title):
            continue
        if re.search(r"^\d+\s+results?", title, re.I):
            continue
        if not looks_like_ai(title) and not looks_like_ai(url):
            continue
        if not looks_like_course(title) and not re.search(r"course|learn|training", url, re.I):
            continue
        host = urlparse(url).netloc.replace("www.", "")
        cert, tipo = detect_cert(title)
        course = make_course(
            title, url, host,
            descripcion=title,
            certificado=cert, tipo_cert=tipo,
            gratis=True, source_type="hub",
        )
        if course:
            items.append(course)

    logger.info(
        f"🎓 Discovery: {len(items)} cursos "
        f"(hubs={len(hub_urls)}, search={len(search_urls)}, fetch={len(to_fetch)})"
    )
    return items


# ── Merge / persistencia ──────────────────────────────────────────────────────

def dedup_courses(items: list[dict]) -> list[dict]:
    seen: dict[str, dict] = {}
    for item in items:
        if not item:
            continue
        key = normalize_url(item.get("enlace", ""))
        if not key:
            continue
        if key in seen:
            # preferir entrada con certificado o descripción más rica
            prev = seen[key]
            score_new = (1 if item.get("certificado") else 0) + len(item.get("descripcion", "")) // 50
            score_prev = (1 if prev.get("certificado") else 0) + len(prev.get("descripcion", "")) // 50
            if score_new > score_prev:
                seen[key] = item
        else:
            seen[key] = item
    return list(seen.values())


def merge_with_existing(new_items: list[dict], path: Path = COURSES_PATH) -> list[dict]:
    existing: list[dict] = []
    if path.exists():
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, list):
                existing = data
        except Exception:
            existing = []
    combined = dedup_courses(new_items + existing)
    combined = [c for c in combined if c.get("gratis", True)]
    # Al capar, mantener diversidad de fuentes (si no, un hub grande vacía el pool)
    combined.sort(key=lambda c: c.get("ts", ""), reverse=True)
    if len(combined) <= MAX_COURSES:
        return combined
    by_fuente: dict[str, list[dict]] = {}
    for c in combined:
        by_fuente.setdefault(c.get("fuente", "?"), []).append(c)
    # round-robin entre fuentes
    picked: list[dict] = []
    seen_urls: set[str] = set()
    while len(picked) < MAX_COURSES:
        added = False
        for fuente, group in by_fuente.items():
            if len(picked) >= MAX_COURSES:
                break
            while group:
                c = group.pop(0)
                key = normalize_url(c.get("enlace", ""))
                if key in seen_urls:
                    continue
                picked.append(c)
                seen_urls.add(key)
                added = True
                break
        if not added:
            break
    # rellenar si round-robin no cubrió el cap (fuentes agotadas)
    if len(picked) < MAX_COURSES:
        for c in combined:
            if len(picked) >= MAX_COURSES:
                break
            key = normalize_url(c.get("enlace", ""))
            if key not in seen_urls:
                picked.append(c)
                seen_urls.add(key)
    return picked[:MAX_COURSES]


def collect_all() -> list[dict]:
    """Ejecuta todas las capas de fuentes. Cada fuente es tolerante a fallos."""
    scrapers = [
        ("claude_academy", scrape_claude_academy),
        ("class_central", scrape_class_central),
        ("edx", scrape_edx),
        ("huggingface", scrape_huggingface),
        ("deeplearning_ai", scrape_deeplearning_ai),
        ("fastai", scrape_fastai),
        ("oracle_mylearn", scrape_oracle_mylearn),
        ("ms_learn", scrape_ms_learn),
        ("awesome_lists", scrape_awesome_lists),
        ("discovery", discover_web),
    ]
    all_items: list[dict] = []
    for name, fn in scrapers:
        try:
            batch = fn()
            all_items.extend(batch or [])
            logger.info(f"  ✓ {name}: {len(batch or [])}")
        except Exception as e:
            logger.error(f"  ✗ {name}: {type(e).__name__}: {e}")
    return dedup_courses(all_items)


def run(dry_run: bool = False) -> list[dict]:
    logger.info("🚀 scrape_ai_courses.py — inicio")
    fresh = collect_all()
    merged = merge_with_existing(fresh)
    if dry_run:
        logger.info(f"[dry-run] {len(fresh)} nuevos · {len(merged)} total (no se guarda)")
        for i, c in enumerate(merged[:15], 1):
            cert = "🎓" if c.get("certificado") else "📚"
            print(f"{i}. {cert} {c.get('titulo')} — {c.get('fuente')} | {c.get('enlace')}")
        return merged
    COURSES_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(COURSES_PATH, "w", encoding="utf-8") as f:
        json.dump(merged, f, indent=2, ensure_ascii=False)
    n_cert = sum(1 for c in merged if c.get("certificado"))
    logger.info(
        f"💾 {len(merged)} cursos en {COURSES_PATH} "
        f"(+{len(fresh)} frescos, {n_cert} con cert/badge)"
    )
    return merged


def main():
    parser = argparse.ArgumentParser(description="Scrape free AI courses from the web")
    parser.add_argument("--dry-run", action="store_true", help="No escribir JSON, solo mostrar")
    args = parser.parse_args()
    run(dry_run=args.dry_run)


if __name__ == "__main__":
    main()
