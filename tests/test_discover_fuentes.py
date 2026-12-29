"""
test_discover_fuentes.py — Descubrimiento automático de fuentes (sin red).

Cubre la lógica pura: normalización/novedad contra FUENTES, categorías,
parseo de feeds (RSS/Atom), contenido reciente (con `_get` mockeado),
historial de sugeridas, snippet para pegar, mensaje del digest y filtrado
por score.
"""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

SCRIPT_DIR = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPT_DIR))

from tools import discover_fuentes as df  # noqa: E402

AHORA = datetime(2026, 12, 30, 12, 0, tzinfo=timezone.utc)

RSS_RECIENTE = """<?xml version="1.0"?>
<rss version="2.0"><channel>
  <item><title>a</title><pubDate>Mon, 28 Dec 2026 10:00:00 +0000</pubDate></item>
  <item><title>b</title><pubDate>Sun, 27 Dec 2026 10:00:00 +0000</pubDate></item>
  <item><title>c</title><pubDate>Wed, 01 Jul 2026 10:00:00 +0000</pubDate></item>
</channel></rss>"""

RSS_VIEJO = """<?xml version="1.0"?>
<rss version="2.0"><channel>
  <item><title>a</title><pubDate>Wed, 01 Jan 2025 10:00:00 +0000</pubDate></item>
  <item><title>b</title><pubDate>Thu, 02 Jan 2025 10:00:00 +0000</pubDate></item>
</channel></rss>"""

ATOM = """<?xml version="1.0"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <entry><title>x</title><updated>2026-12-29T08:00:00Z</updated></entry>
  <entry><title>y</title><updated>2026-12-28T08:00:00Z</updated></entry>
</feed>"""


# ── Normalización / novedad ─────────────────────────────────────────────────

def test_normalizar_dominio():
    assert df.normalizar_dominio("https://www.Xataka.com/noticias/") == "xataka.com"
    assert df.normalizar_dominio("http://elpais.com") == "elpais.com"
    assert df.normalizar_dominio("") == ""
    assert df.normalizar_dominio("https://blog.foo.com:8080/x") == "blog.foo.com"


def test_normalizar_url():
    assert df.normalizar_url("https://www.github.com/topics/ia?o=desc") == "github.com/topics/ia"
    assert df.normalizar_url("https://foo.com/noticias/") == "foo.com/noticias"
    assert df.normalizar_url("https://foo.com/#top") == "foo.com"


def test_mismo_dominio_subdominios():
    assert df._mismo_dominio("blog.foo.com", "foo.com")
    assert df._mismo_dominio("foo.com", "foo.com")
    assert not df._mismo_dominio("notxataka.com", "xataka.com")
    assert not df._mismo_dominio("foo.com", "bar.com")


def test_ya_existe_dominio_conocido():
    dominios = {"xataka.com", "theverge.com"}
    urls = {"github.com/topics/ia"}
    assert df.ya_existe("https://www.xataka.com/tech", dominios, urls)
    assert df.ya_existe("https://blog.theverge.com/", dominios, urls)
    assert not df.ya_existe("https://xatakafake.com/", dominios, urls)


def test_ya_existe_github_compara_ruta_completa():
    dominios = set()
    urls = {"github.com/topics/ia", "github.com/ethicalml/awesome-agentic-engineering-resources"}
    # Mismo dominio distinta ruta → NO existe (candidata nueva válida)
    assert not df.ya_existe("https://github.com/sindresorhus/awesome", dominios, urls)
    # Misma ruta → ya existe
    assert df.ya_existe("https://github.com/topics/ia?o=desc", dominios, urls)


def test_ya_existe_dominio_ruido():
    assert df.ya_existe("https://youtube.com/@canal", set(), set())
    assert df.ya_existe("https://www.facebook.com/pg/x", set(), set())


def test_categoria_fuente():
    assert df.categoria_fuente("FormulaTV Calendario", {"url": "https://formulatv.com/"}) == "cine"
    assert df.categoria_fuente("SensaCine Estrenos", {"proyecto": "cine"}) == "cine"
    assert df.categoria_fuente("Mi blog", {"tipo": "herramienta"}) == "herramientas"
    assert df.categoria_fuente("The Verge", {"url": "https://theverge.com"}) == "noticias"


# ── Feeds ───────────────────────────────────────────────────────────────────

def test_parse_feed_rss():
    fechas = df.parse_feed_fechas(RSS_RECIENTE)
    assert len(fechas) == 3
    assert all(f.tzinfo is not None for f in fechas)


def test_parse_feed_atom():
    fechas = df.parse_feed_fechas(ATOM)
    assert len(fechas) == 2


def test_parse_feed_invalido():
    assert df.parse_feed_fechas("no es xml") == []
    assert df.parse_feed_fechas("") == []


def test_fecha_iso_y_rfc():
    assert df._fecha("Mon, 28 Dec 2026 10:00:00 +0000") == datetime(2026, 12, 28, 10, 0, tzinfo=timezone.utc)
    assert df._fecha("2026-12-29T08:00:00Z") == datetime(2026, 12, 29, 8, 0, tzinfo=timezone.utc)
    assert df._fecha("basura") is None
    assert df._fecha("") is None


def test_contenido_reciente_con_feed(monkeypatch):
    html = "<html><head><link rel='alternate' type='application/rss+xml' href='/feed'></head></html>"

    def fake_get(url, timeout=8):
        assert url.endswith("/feed")
        return RSS_RECIENTE

    monkeypatch.setattr(df, "_get", fake_get)
    ok, feed, motivo = df.contenido_reciente("https://ejemplo.com/", html)
    assert ok
    assert feed == "https://ejemplo.com/feed"
    assert "feed" in motivo


def test_contenido_reciente_feed_viejo_cae_a_enlaces(monkeypatch):
    html = "<html><body><h2><a href='/noticia-1'>x</a></h2></body></html>"

    def fake_get(url, timeout=8):
        return RSS_VIEJO if url.endswith("/feed") else ""

    monkeypatch.setattr(df, "_get", fake_get)
    ok, feed, motivo = df.contenido_reciente("https://ejemplo.com/", html)
    assert not ok
    assert "sin feed" in motivo or "recencia" in motivo


def test_contenido_reciente_pagina_sin_feed(monkeypatch):
    enlaces = "".join(f"<article><a href='/n{i}'>n{i}</a></article>" for i in range(6))
    html = f"<html><body>{enlaces}</body></html>"

    def fake_get(url, timeout=8):
        raise df.requests.RequestException("404")

    monkeypatch.setattr(df, "_get", fake_get)
    ok, feed, motivo = df.contenido_reciente("https://ejemplo.com/", html)
    assert ok
    assert feed is None
    assert "enlaces" in motivo


def test_descubrir_feed_link_alternate():
    html = ("<html><head><link rel='alternate' type='application/atom+xml' "
            "href='https://ejemplo.com/atom.xml'></head></html>")
    assert df.descubrir_feed("https://ejemplo.com/", html) == "https://ejemplo.com/atom.xml"
    assert df.descubrir_feed("https://ejemplo.com/", "<html></html>") is None


# ── Validación en lote (mockeada, sin red) ──────────────────────────────────

def test_validar_en_lote_dedup_y_descartes(monkeypatch):
    def fake_validar(c, dominios, urls):
        if "muerta" in c["url"]:
            return None, "caída (HTTP 404)"
        return c, "ok"

    monkeypatch.setattr(df, "validar_candidata", fake_validar)
    candidatas = [
        {"nombre": "Viva", "url": "https://viva.com/"},
        {"nombre": "Viva dup", "url": "https://viva.com/"},      # misma URL → dedup
        {"nombre": "Muerta", "url": "https://muerta.com/"},
    ]
    validas, descartes = df.validar_en_lote(candidatas, set(), set())
    assert [c["nombre"] for c in validas] == ["Viva"]
    assert descartes == [("Muerta", "caída (HTTP 404)")]


# ── Historial ───────────────────────────────────────────────────────────────

def test_registrar_y_dominios_sugeridos():
    historial = {"sugeridas": [
        {"url": "https://vieja.com/x", "fecha": "2026-01-01"},      # >180d → purga
        {"url": "https://reciente.com/", "fecha": "2026-12-30"},
    ]}
    nuevo = df.registrar_sugeridas(
        historial, [{"url": "https://nueva.com/blog/", "categoria": "noticias"}],
        hoy=AHORA,
    )
    urls = [r["url"] for r in nuevo["sugeridas"]]
    assert "https://vieja.com/x" not in urls                    # purgada
    assert "https://reciente.com/" in urls
    assert "https://nueva.com/blog/" in urls

    dominios = df.dominios_sugeridos(nuevo, hoy=AHORA)
    assert "reciente.com" in dominios
    assert "nueva.com" in dominios
    assert "vieja.com" not in dominios


def test_historial_archivo_temporal(tmp_path):
    path = tmp_path / "fuentes_sugeridas.json"
    df.guardar_historial({"sugeridas": []}, path)
    assert df.cargar_historial(path) == {"sugeridas": []}
    path.write_text("corrupto", encoding="utf-8")
    assert df.cargar_historial(path) == {"sugeridas": []}


# ── Snippet y mensaje ───────────────────────────────────────────────────────

def test_snippet_noticia():
    linea = df.snippet_linea({
        "nombre": "Ejemplo Blog", "url": "https://ejemplo.com/",
        "rss": "https://ejemplo.com/feed", "selector": "article a[href]",
        "categoria": "noticias",
    })
    assert linea.startswith('    "Ejemplo Blog": {')
    assert linea.endswith(",")
    assert '"rss": "https://ejemplo.com/feed"' in linea
    assert '"tipo": "noticia"' in linea          # default para noticias


def test_snippet_cine_y_herramienta():
    cine = df.snippet_linea({"nombre": "Estrenos X", "url": "https://x.com/", "categoria": "cine"})
    assert '"proyecto": "cine"' in cine
    assert "tipo" not in cine

    herramienta = df.snippet_linea({
        "nombre": "awesome-x", "url": "https://github.com/a/awesome-x",
        "categoria": "herramientas", "tipo": "herramienta", "subtipo": "awesome",
        "selector": "article a[href], li a[href]",
    })
    assert '"subtipo": "awesome"' in herramienta
    assert '"proyecto"' not in herramienta


def test_snippet_nombre_con_comillas():
    linea = df.snippet_linea({"nombre": 'Blog "raro"', "url": "https://x.com/", "categoria": "noticias"})
    assert '\\"raro\\"' in linea  # JSON-escapeado → sigue siendo línea válida


def test_construir_mensaje_secciones_y_limites():
    candidatas = [
        {"nombre": "A", "url": "https://a.com/", "categoria": "noticias",
         "score": 9, "origen": "hn", "razon": "buena", "detalle": "feed con 3 items ≤30d"},
        {"nombre": "B", "url": "https://github.com/b/awesome-b", "categoria": "herramientas",
         "score": 8, "origen": "github"},
    ]
    msg = df.construir_mensaje(candidatas, validadas=2, revisadas=40,
                               descartes=[("X", "caída (HTTP 404)")], hoy=AHORA)
    assert "🔎 Fuentes candidatas — 30/12/2026" in msg
    assert "2 validadas de 40 revisadas" in msg
    assert "mostrando" not in msg                       # se muestran todas
    assert "📰 NOTICIAS TECH (1)" in msg
    assert "🛠 HERRAMIENTAS/DEV (1)" in msg
    assert "🎬 CINE" not in msg                          # sin candidatas de cine
    assert "Pegar:" in msg
    assert "Descartes:" in msg


def test_construir_mensaje_indica_mostrando():
    candidatas = [{"nombre": "A", "url": "https://a.com/", "categoria": "noticias", "score": 9}]
    msg = df.construir_mensaje(candidatas, validadas=7, revisadas=18,
                               descartes=[], hoy=AHORA)
    assert "7 validadas de 18 revisadas · mostrando 1" in msg


# ── JSON de la IA y score ───────────────────────────────────────────────────

def test_extraer_json():
    assert df._extraer_json('[{"i": 0}]', list) == [{"i": 0}]
    assert df._extraer_json('```json\n[{"i": 1}]\n```', list) == [{"i": 1}]
    assert df._extraer_json('{"a": 1}', dict) == {"a": 1}
    assert df._extraer_json("texto sin json", list) is None


def test_puntuar_ia_sin_clave(monkeypatch):
    monkeypatch.setitem(df.CONFIG, "GEMINI_KEY", None)
    salida = df.puntuar_ia([{"nombre": "X", "categoria": "noticias", "razon": "enlazada desde Y"}])
    assert salida[0]["score"] == df.UMBRAL_SCORE
    assert "sin evaluar IA" in salida[0]["razon"]


def test_umbral_score_filtra():
    candidatas = [
        {"nombre": "Buena", "score": 8, "categoria": "noticias"},
        {"nombre": "Mala", "score": 4, "categoria": "noticias"},
    ]
    finalistas = [c for c in candidatas if c.get("score", 0) >= df.UMBRAL_SCORE]
    assert [c["nombre"] for c in finalistas] == ["Buena"]
