#!/usr/bin/env python3
"""
discover_fuentes.py — Descubrimiento automático de fuentes candidatas.

Estrategias (todas sin claves salvo Gemini):
  1. IA (Gemini)  → sugiere blogs tech, directorios/awesome lists y páginas
                     de cine que no estamos siguiendo.
  2. Blogrolls     → enlaces salientes de las fuentes existentes.
  3. HN Algolia    → dominios de noticias tech que aparecen repetidos (30 días).
  4. GitHub API    → awesome lists populares (topic:awesome-list).

Validación estricta antes de proponer: dominio/URL no está en FUENTES ni en
el historial, la URL responde y tiene contenido reciente (feed con ≥2 items
≤30 días, o ≥5 enlaces de artículos). Puntuación IA ≥7.

Envía un digest por Telegram con la línea lista para pegar en
`scripts/utils/constants_sources.py`. El historial
`files/fuentes_sugeridas.json` evita repetir candidatas (se purga a 180 días).

Uso:
    python -m scripts.tools.discover_fuentes
    python -m scripts.tools.discover_fuentes --dry-run   # sin enviar ni guardar
"""
import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from utils.constants_downloadfile import (  # noqa: E402
    CONFIG, FUENTES, TIPO_KEY, TIPO_VAL_HERRAMIENTA,
)
from utils.disponibilidad import verificar_url  # noqa: E402
from utils.telegram_client import TelegramClient  # noqa: E402

HISTORIAL_PATH = ROOT / "files" / "fuentes_sugeridas.json"
HISTORIAL_DIAS = 180
UMBRAL_SCORE = 7
MAX_POR_CATEGORIA = 2
TIMEOUT = 10
MAX_WORKERS = 6

UA = {
    "User-Agent": (
        "Mozilla/5.11 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

CATEGORIAS = {
    "noticias": "📰 NOTICIAS TECH",
    "herramientas": "🛠 HERRAMIENTAS/DEV",
    "cine": "🎬 CINE/SERIES",
}

DOMINIO_RUIDO = {
    "facebook.com", "twitter.com", "x.com", "instagram.com", "youtube.com",
    "youtu.be", "linkedin.com", "tiktok.com", "pinterest.com", "amazon.com",
    "amazon.es", "google.com", "apple.com", "whatsapp.com", "t.me",
    "telegram.me", "reddit.com", "wikipedia.org", "web.archive.org",
    "github.com", "gist.github.com", "patreon.com", "buymeacoffee.com",
}

CINE_RE = re.compile(
    r"(^|[^\w])(cines?|pel[ií]culas?|series?|netflix|trailers?|estrenos?"
    r"|tvmaze|formulatv|sensacine|filmaffinity|filmin|imdb|tmdb)(?![\w])",
    re.I,
)


# ── Normalización / novedad (puro) ──────────────────────────────────────────

def normalizar_dominio(url: str) -> str:
    """Host en minúsculas sin www ni esquema."""
    if not url:
        return ""
    host = urlparse(url if "//" in url else "https://" + url).hostname or ""
    host = host.lower()
    return host[4:] if host.startswith("www.") else host


def normalizar_url(url: str) -> str:
    """URL comparable: sin esquema (https), sin www, query, fragmento ni / final."""
    if not url:
        return ""
    p = urlparse(url if "//" in url else "https://" + url)
    host = (p.hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    path = p.path.rstrip("/")
    return f"{host}{path}"


def dominios_conocidos(fuentes: dict) -> set:
    dominios = set()
    for info in fuentes.values():
        for campo in ("url", "rss", "yt"):
            d = normalizar_dominio(info.get(campo, ""))
            if d:
                dominios.add(d)
    return dominios


def urls_conocidas(fuentes: dict) -> set:
    urls = set()
    for info in fuentes.values():
        for campo in ("url", "rss", "yt"):
            u = normalizar_url(info.get(campo, ""))
            if u:
                urls.add(u)
    return urls


def _mismo_dominio(a: str, b: str) -> bool:
    """Igualdad de dominio teniendo en cuenta subdominios (foo.com vs blog.foo.com)."""
    if not a or not b:
        return False
    return a == b or a.endswith("." + b) or b.endswith("." + a)


def ya_existe(url: str, dominios: set, urls: set) -> bool:
    """¿La URL propuesta ya está cubierta por FUENTES?

    `github.com` compartido por todos los repos → se compara la ruta completa;
    el resto → dominio (con subdominios).
    """
    if not url:
        return True
    norm = normalizar_url(url)
    if norm.startswith("github.com"):
        return norm in urls
    dom = normalizar_dominio(url)
    if dom in DOMINIO_RUIDO:
        return True
    return any(_mismo_dominio(dom, conocido) for conocido in dominios)


def categoria_fuente(nombre: str, info: dict) -> str:
    """Categoría de una fuente existente (misma heurística que la web)."""
    if info.get("proyecto") == "cine":
        return "cine"
    if info.get(TIPO_KEY) == TIPO_VAL_HERRAMIENTA:
        return "herramientas"
    if CINE_RE.search(nombre):
        return "cine"
    return "noticias"


# ── Feeds y contenido reciente ──────────────────────────────────────────────

def _fecha(texto: str):
    """pubDate RSS (RFC) o fecha ISO Atom → datetime aware (UTC) o None."""
    if not texto:
        return None
    texto = texto.strip()
    try:
        d = parsedate_to_datetime(texto)
    except (TypeError, ValueError):
        try:
            d = datetime.fromisoformat(texto.replace("Z", "+00:00"))
        except ValueError:
            return None
    if d is None:
        return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d


def parse_feed_fechas(texto: str) -> list:
    """Fechas de un RSS/Atom (stdlib). Lista vacía si no parsea."""
    try:
        raiz = ET.fromstring(texto)
    except ET.ParseError:
        return []
    fechas = []
    for item in raiz.iter():
        tag = item.tag.split("}")[-1].lower()
        if tag in ("pubdate", "updated", "published", "date"):
            f = _fecha(item.text or "")
            if f:
                fechas.append(f)
    return fechas


def descubrir_feed(url: str, html: str):
    """URL del feed vía <link rel=alternate> o None."""
    soup = BeautifulSoup(html, "html.parser")
    for link in soup.find_all("link", href=True):
        rel = " ".join(link.get("rel") or []).lower()
        tipo = (link.get("type") or "").lower()
        if "alternate" in rel and ("rss" in tipo or "atom" in tipo):
            return urljoin(url, link["href"])
    return None


def _get(url: str, timeout: int = TIMEOUT) -> str:
    resp = requests.get(url, timeout=timeout, headers=UA, allow_redirects=True)
    resp.raise_for_status()
    return resp.text


def contenido_reciente(url: str, html: str, dias: int = 30):
    """(ok, feed_url, motivo). Exige feed con ≥2 items ≤dias, o ≥5 enlaces
    de artículos en la página (cuando no hay feed fechado)."""
    feed = descubrir_feed(url, html)
    candidatos = [feed] if feed else []
    base = url.rstrip("/")
    candidatos += [base + p for p in ("/feed", "/rss", "/index.xml", "/atom.xml", "/feed.xml")]

    limite = datetime.now(timezone.utc) - timedelta(days=dias)
    vistos = set()
    for fuente in candidatos:
        if not fuente or fuente in vistos:
            continue
        vistos.add(fuente)
        try:
            texto = _get(fuente, timeout=8)
        except (requests.RequestException, ValueError):
            continue
        fechas = parse_feed_fechas(texto)
        if not fechas:
            continue
        recientes = [f for f in fechas if f >= limite]
        if len(recientes) >= 2:
            return True, fuente, f"feed con {len(recientes)} items ≤{dias}d"
        if fechas:
            return False, fuente, f"feed sin recencia ({len(recientes)} items ≤{dias}d)"

    soup = BeautifulSoup(html, "html.parser")
    enlaces = set()
    for a in soup.select("article a[href], h2 a[href], h3 a[href], .post a[href]"):
        href = urljoin(url, a.get("href", ""))
        if href.startswith("http") and normalizar_dominio(href) == normalizar_dominio(url):
            enlaces.add(href.split("#")[0])
    if len(enlaces) >= 5:
        return True, None, f"{len(enlaces)} enlaces de artículos (sin feed fechado)"
    return False, None, "sin feed ni suficientes artículos"


# ── Estrategias de descubrimiento ───────────────────────────────────────────

def _http_get(url: str, timeout: int = TIMEOUT) -> str:
    resp = requests.get(url, timeout=timeout, headers=UA, allow_redirects=True)
    resp.raise_for_status()
    return resp.text


def _dominios_fuente() -> list:
    dominios = sorted(dominios_conocidos(FUENTES))
    return dominios[:250]


def sugerencias_ia() -> list:
    """Gemini propone fuentes nuevas de las 3 categorías (JSON)."""
    if not CONFIG.get("GEMINI_KEY"):
        print("ℹ️  Sin GEMINI_KEY: se omite la estrategia IA.")
        return []
    from google import genai

    dominios = _dominios_fuente()
    prompt = f"""Eres curador de fuentes de scraping para el proyecto "Tech Pulse".
Estos dominios ya los seguimos (NO los repitas ni subdominios de ellos):
{", ".join(dominios)}

Propón fuentes NUEVAS en las tres categorías:
- noticias: blogs/portales de noticias tecnológicas (español e inglés)
- herramientas: awesome lists o directorios de herramientas dev/IA en GitHub
- cine: páginas de estrenos/calendarios de películas y series (español)

Ejemplos que YA están incluidos (no repetir): xataka.com, theverge.com,
arstechnica.com, github.com/topics/ia, formulatv.com, sensacine.com, filmaffinity.com.

Devuelve SOLO un JSON (sin markdown, sin texto) con 3 propuestas por categoría:
[{{"nombre": "...", "url": "https://...", "categoria": "noticias|herramientas|cine", "idioma": "es|en", "razon": "máx 10 palabras"}}]
URLs reales y visitables."""

    client = genai.Client(api_key=CONFIG.get("GEMINI_KEY"))
    for modelo in CONFIG.get("AI_MODELS", []):
        try:
            resp = client.models.generate_content(model=modelo, contents=prompt)
            crudo = resp.text or ""
        except Exception as e:  # cuota/404/error → siguiente modelo
            print(f"⚠️  IA ({modelo}): {type(e).__name__}")
            continue
        datos = _extraer_json(crudo, list)
        if datos:
            return datos
    print("⚠️  IA: sin resultados tras probar todos los modelos.")
    return []


def _extraer_json(texto: str, tipo):
    """Extrae el primer array/objeto JSON de la respuesta (con o sin fences)."""
    limpio = re.sub(r"```(?:json)?|```", "", texto or "").strip()
    for patron in (r"\[.*\]", r"\{.*\}"):
        m = re.search(patron, limpio, re.DOTALL)
        if m:
            try:
                datos = json.loads(m.group(0))
            except ValueError:
                continue
            if isinstance(datos, tipo):
                return datos
    return None


def sugerencias_blogrolls() -> list:
    """Enlaces salientes de las fuentes existentes → dominios nuevos."""
    with_url = [
        (nombre, info) for nombre, info in FUENTES.items()
        if info.get("url") and not normalizar_url(info["url"]).startswith("github.com")
    ]
    # Prioriza noticias y cine (los blogrolls de blogs son los útiles)
    orden = sorted(with_url, key=lambda p: 0 if categoria_fuente(*p) == "cine" else 1)
    elegidas = orden[:12]

    candidatas, vistos = [], set()
    for nombre, info in elegidas:
        cat = categoria_fuente(nombre, info)
        try:
            html = _http_get(info["url"], timeout=8)
        except (requests.RequestException, ValueError):
            continue
        soup = BeautifulSoup(html, "html.parser")
        for a in soup.find_all("a", href=True):
            href = urljoin(info["url"], a["href"])
            dom = normalizar_dominio(href)
            if not dom or dom in vistos or dom in DOMINIO_RUIDO:
                continue
            if _mismo_dominio(dom, normalizar_dominio(info["url"])):
                continue
            if ya_existe(href, dominios_conocidos(FUENTES), urls_conocidas(FUENTES)):
                continue
            vistos.add(dom)
            candidatas.append({
                "nombre": dom.split(".")[0].capitalize(),
                "url": f"https://{dom}/",
                "categoria": cat,
                "origen": "blogroll",
                "razon": f"enlazada desde «{nombre}»",
            })
            if len(candidatas) >= 8:
                return candidatas
    return candidatas


def sugerencias_hn() -> list:
    """Dominios de noticias repetidos en HN (últimos 30 días, ≥2 menciones)."""
    desde = int((datetime.now(timezone.utc) - timedelta(days=30)).timestamp())
    url = (
        "https://hn.algolia.com/api/v1/search?tags=story"
        f"&numericFilters=created_at_i>{desde}&hitsPerPage=1000"
    )
    try:
        datos = requests.get(url, timeout=15, headers=UA).json()
    except (requests.RequestException, ValueError) as e:
        print(f"⚠️  HN: {e}")
        return []

    conteo = {}
    for hit in datos.get("hits", []):
        enlace = hit.get("url") or ""
        dom = normalizar_dominio(enlace)
        if not dom or dom in DOMINIO_RUIDO or ya_existe(
            enlace, dominios_conocidos(FUENTES), urls_conocidas(FUENTES)
        ):
            continue
        if dom.startswith("github.") or dom.endswith(".github.io"):
            continue
        reg = conteo.setdefault(dom, {"n": 0, "url": f"https://{dom}/", "titulo": ""})
        reg["n"] += 1
        if not reg["titulo"] and hit.get("title"):
            reg["titulo"] = hit["title"]

    top = sorted(conteo.items(), key=lambda kv: -kv[1]["n"])[:5]
    return [
        {
            "nombre": dom.split(".")[0].capitalize(),
            "url": datos_["url"],
            "categoria": "noticias",
            "origen": "hn",
            "razon": f"{datos_['n']} menciones en HN (30d)",
        }
        for dom, datos_ in top if datos_["n"] >= 2
    ]


def sugerencias_github() -> list:
    """Awesome lists populares por GitHub search (topic:awesome-list)."""
    url = ("https://api.github.com/search/repositories"
           "?q=topic:awesome-list&sort=stars&order=desc&per_page=30")
    try:
        resp = requests.get(
            url, timeout=15,
            headers={**UA, "Accept": "application/vnd.github+json"},
        )
        items = resp.json().get("items", [])
    except (requests.RequestException, ValueError) as e:
        print(f"⚠️  GitHub: {e}")
        return []

    limite = datetime.now(timezone.utc) - timedelta(days=180)
    candidatas = []
    for repo in items:
        html_url = repo.get("html_url") or ""
        if not html_url:
            continue
        pushed = _fecha(repo.get("pushed_at") or "")
        if pushed and pushed < limite:
            continue
        if ya_existe(html_url, dominios_conocidos(FUENTES), urls_conocidas(FUENTES)):
            continue
        nombre = repo.get("name") or html_url.rsplit("/", 1)[-1]
        candidatas.append({
            "nombre": nombre,
            "url": html_url,
            "categoria": "herramientas",
            "origen": "github",
            "score_previo": 8,  # lista popular ya validada por estrellas
            "razon": f"{repo.get('stargazers_count', 0)}★ en GitHub",
            "tipo": "herramienta",
            "subtipo": "awesome",
            "selector": "article a[href], li a[href]",
        })
        if len(candidatas) >= 5:
            break
    return candidatas


# ── Validación estricta ─────────────────────────────────────────────────────

def validar_candidata(c: dict, dominios: set, urls: set) -> tuple:
    """→ (candidata|None, motivo). Red: verificar_url + contenido reciente."""
    if ya_existe(c.get("url", ""), dominios, urls):
        return None, "ya en FUENTES"
    vivo, detalle = verificar_url(c["url"])
    if not vivo:
        return None, f"caída ({detalle})"
    try:
        html = _http_get(c["url"], timeout=10)
    except (requests.RequestException, ValueError) as e:
        return None, f"GET {type(e).__name__}"
    ok, feed, motivo = contenido_reciente(c["url"], html)
    if not ok:
        return None, motivo
    if feed:
        c["rss"] = feed
    c["detalle"] = motivo
    return c, motivo


def validar_en_lote(candidatas: list, dominios: set, urls: set) -> tuple:
    """→ (válidas, descartes). Dedup por dominio/URL antes de la red."""
    unicas, vistas = [], set()
    for c in candidatas:
        clave = normalizar_url(c.get("url", ""))
        if not clave or clave in vistas:
            continue
        vistas.add(clave)
        unicas.append(c)

    validas, descartes = [], []
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        futs = {pool.submit(validar_candidata, c, dominios, urls): c for c in unicas}
        for fut in as_completed(futs):
            c = futs[fut]
            try:
                res, motivo = fut.result()
            except Exception as e:  # defensa: nunca tumbar el run
                res, motivo = None, type(e).__name__
            if res:
                validas.append(res)
            else:
                descartes.append((c.get("nombre", "?"), motivo))
    return validas, descartes


# ── Puntuación IA (lote) ────────────────────────────────────────────────────

def puntuar_ia(candidatas: list) -> list:
    """Asigna score 0-10 con Gemini. Sin clave → score neutral (7)."""
    if not candidatas:
        return candidatas
    if not CONFIG.get("GEMINI_KEY"):
        for c in candidatas:
            c.setdefault("score", UMBRAL_SCORE)
            razon = c.get("razon", "")
            if "sin evaluar IA" not in razon:
                c["razon"] = (razon + " · ") if razon else ""
                c["razon"] += "sin evaluar IA"
        return candidatas

    from google import genai

    listado = "\n".join(
        f'{i}) [{c["categoria"]}] {c["nombre"]} — {c["url"]} — {c.get("razon", "")}'
        for i, c in enumerate(candidatas)
    )
    prompt = f"""Puntúa de 0 a 10 cada candidata a fuente de scraping del proyecto Tech Pulse.
Criterios: calidad del sitio, actividad reciente, que publique contenido propio
(¡no agregadores ni spam!), y que encaje en su categoría.
Devuelve SOLO JSON (sin markdown): [{{"i": 0, "score": 8, "razon": "máx 8 palabras"}}]
Candidatas:
{listado}"""

    client = genai.Client(api_key=CONFIG.get("GEMINI_KEY"))
    for modelo in CONFIG.get("AI_MODELS", []):
        try:
            resp = client.models.generate_content(model=modelo, contents=prompt)
            datos = _extraer_json(resp.text or "", list)
        except Exception as e:
            print(f"⚠️  Score IA ({modelo}): {type(e).__name__}")
            continue
        if datos:
            por_i = {d.get("i"): d for d in datos if isinstance(d, dict)}
            for i, c in enumerate(candidatas):
                d = por_i.get(i) or {}
                c["score"] = int(d.get("score", UMBRAL_SCORE))
                if d.get("razon"):
                    c["razon"] = str(d["razon"])[:60]
            return candidatas

    for c in candidatas:
        c.setdefault("score", UMBRAL_SCORE)
    return candidatas


# ── Historial (evita repetir) ───────────────────────────────────────────────

def cargar_historial(path: Path = HISTORIAL_PATH) -> dict:
    try:
        datos = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(datos, dict) and isinstance(datos.get("sugeridas"), list):
            return datos
    except (OSError, ValueError):
        pass
    return {"sugeridas": []}


def dominios_sugeridos(historial: dict, hoy: datetime = None) -> set:
    hoy = hoy or datetime.now(timezone.utc)
    limite = hoy - timedelta(days=HISTORIAL_DIAS)
    salidas = set()
    for reg in historial.get("sugeridas", []):
        try:
            fecha = datetime.fromisoformat(reg["fecha"]).replace(tzinfo=timezone.utc)
        except (KeyError, ValueError):
            continue
        if fecha >= limite:
            salidas.add(normalizar_dominio(reg.get("url", "")) or reg.get("dominio", ""))
    return {s for s in salidas if s}


def registrar_sugeridas(historial: dict, candidatas: list, hoy: datetime = None) -> dict:
    hoy = hoy or datetime.now(timezone.utc)
    limite = hoy - timedelta(days=HISTORIAL_DIAS)
    vivas = [
        r for r in historial.get("sugeridas", [])
        if _fecha_seguro(r.get("fecha", "")) and _fecha_seguro(r.get("fecha", "")) >= limite
    ]
    for c in candidatas:
        vivas.append({
            "url": c.get("url", ""),
            "dominio": normalizar_dominio(c.get("url", "")),
            "fecha": hoy.date().isoformat(),
            "categoria": c.get("categoria", ""),
        })
    return {"sugeridas": vivas}


def _fecha_seguro(texto: str):
    try:
        return datetime.fromisoformat(texto).replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


def guardar_historial(historial: dict, path: Path = HISTORIAL_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(historial, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8", newline="\n",
    )


# ── Snippet y mensaje ───────────────────────────────────────────────────────

def snippet_linea(c: dict) -> str:
    """Línea lista para pegar dentro de FUENTES en constants_sources.py."""
    info = {}
    if c.get("url"):
        info["url"] = c["url"]
    if c.get("rss"):
        info["rss"] = c["rss"]
    if c.get("selector"):
        info["selector"] = c["selector"]
    if c.get("tipo"):
        info["tipo"] = c["tipo"]
    if c.get("subtipo"):
        info["subtipo"] = c["subtipo"]
    if c.get("categoria") == "cine":
        info["proyecto"] = "cine"
    elif c.get("categoria") == "noticias" and not c.get("tipo"):
        info["tipo"] = "noticia"
    cuerpo = json.dumps(info, ensure_ascii=False)
    return f"    {json.dumps(c.get('nombre', ''), ensure_ascii=False)}: {cuerpo},"


def construir_mensaje(candidatas: list, validadas: int, revisadas: int,
                      descartes: list, hoy: datetime = None) -> str:
    hoy = hoy or datetime.now(timezone.utc)
    fecha = hoy.strftime("%d/%m/%Y")
    lineas = [
        f"🔎 Fuentes candidatas — {fecha}",
        f"{validadas} validadas de {revisadas} revisadas"
        + (f" · mostrando {len(candidatas)}" if len(candidatas) < validadas else ""),
        "Para añadir: copia la línea a scripts/utils/constants_sources.py y haz push",
    ]
    for cat, titulo in CATEGORIAS.items():
        grupo = [c for c in candidatas if c.get("categoria") == cat]
        if not grupo:
            continue
        lineas.append("")
        lineas.append(f"{titulo} ({len(grupo)})")
        for i, c in enumerate(grupo, 1):
            score = c.get("score", "?")
            origen = c.get("origen", "?")
            lineas.append(f'{i}) {c.get("nombre", "?")} — ⭐ {score}/10 · {origen}')
            lineas.append(f'   {c.get("url", "")}')
            if c.get("rss"):
                lineas.append(f'   RSS: {c["rss"]}')
            if c.get("detalle"):
                lineas.append(f'   Valido: {c["detalle"]}')
            if c.get("razon"):
                lineas.append(f'   Por qué: {c["razon"]}')
            lineas.append(f"   Pegar: {snippet_linea(c)}")
    if descartes:
        motivos = {}
        for _, motivo in descartes:
            clave = motivo.split("(")[0].strip()[:40]
            motivos[clave] = motivos.get(clave, 0) + 1
        resumen = ", ".join(f"{k}×{v}" for k, v in sorted(motivos.items(), key=lambda kv: -kv[1])[:5])
        lineas.append("")
        lineas.append(f"Descartes: {resumen}")
    return "\n".join(lineas)


# ── Main ────────────────────────────────────────────────────────────────────

def main() -> int:
    parser = argparse.ArgumentParser(description="Descubre fuentes candidatas y envía digest")
    parser.add_argument("--dry-run", action="store_true",
                        help="sin enviar Telegram ni tocar el historial")
    parser.add_argument("--max-categoria", type=int, default=MAX_POR_CATEGORIA)
    args = parser.parse_args()

    print("🔎 Descubriendo fuentes candidatas…")
    dominios = dominios_conocidos(FUENTES)
    urls = urls_conocidas(FUENTES)
    historial = cargar_historial()
    sugeridas_previas = dominios_sugeridos(historial)

    crudas = []
    for nombre, estrategia in (
        ("IA", sugerencias_ia),
        ("blogrolls", sugerencias_blogrolls),
        ("HN", sugerencias_hn),
        ("GitHub", sugerencias_github),
    ):
        try:
            nuevas = estrategia()
        except Exception as e:
            print(f"⚠️  Estrategia {nombre}: {type(e).__name__}: {e}")
            nuevas = []
        print(f"  · {nombre}: {len(nuevas)} candidatas")
        crudas.extend(nuevas)

    # Filtro de novedad contra historial previo
    nuevas = [
        c for c in crudas
        if normalizar_dominio(c.get("url", "")) not in sugeridas_previas
    ]
    revisadas = len(nuevas)

    validas, descartes = validar_en_lote(nuevas, dominios, urls)
    print(f"  · validadas: {len(validas)} / {revisadas} (descartes: {len(descartes)})")

    validas = puntuar_ia(validas)
    finalistas = [
        c for c in validas if c.get("score", UMBRAL_SCORE) >= UMBRAL_SCORE
    ]
    finalistas.sort(key=lambda c: (-c.get("score", 0), c.get("nombre", "")))

    seleccion = []
    for cat in CATEGORIAS:
        grupo = [c for c in finalistas if c.get("categoria") == cat]
        seleccion.extend(grupo[:args.max_categoria])

    if not seleccion:
        print("ℹ️  Sin candidatas para el digest de hoy.")
        if not args.dry_run and revisadas:
            guardar_historial(registrar_sugeridas(historial, crudas))
        return 0

    mensaje = construir_mensaje(seleccion, len(validas), revisadas, descartes)
    print("\n" + mensaje + "\n")

    if args.dry_run:
        print("🏁 Dry-run: no se envía ni se guarda el historial.")
        return 0

    token, chat = CONFIG.get("TELEGRAM_TOKEN"), CONFIG.get("TELEGRAM_CHAT_ID")
    if not token or not chat:
        print("❌ Faltan TELEGRAM_BOT_TOKEN / TOKEN_API_ID en el entorno.")
        return 1

    client = TelegramClient(bot_token=token, chat_id=chat)
    resp = client.send_message(mensaje, parse_mode=None)
    if resp is not None and resp.ok:
        print(f"✅ Digest enviado a {chat} ({len(seleccion)} candidatas).")
    else:
        detalle = getattr(resp, "text", "sin respuesta") if resp else "sin token/chat"
        print(f"❌ Telegram: {detalle}")
        return 1

    guardar_historial(registrar_sugeridas(historial, crudas))
    print("💾 Historial actualizado.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
