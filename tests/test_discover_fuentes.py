"""
test_discover_fuentes.py — Descubrimiento automático de fuentes (sin red).

Cubre la lógica pura: normalización/novedad contra FUENTES + fuentes web,
categorías, parseo de feeds (RSS/Atom), contenido reciente (con `_get`
mockeado), historial de sugeridas, snippet, alta automática en
`constants_sources.py` (dedup + CRLF + dry-run), informe del run y filtrado
por score.
"""
import json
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


def test_clave_novedad_github_por_ruta():
    assert df.clave_novedad("https://github.com/f/prompts.chat") == "github.com/f/prompts.chat"
    assert df.clave_novedad("https://vidaextra.com/") == "vidaextra.com"
    assert df.clave_novedad("") == ""


def test_historial_no_bloquea_todos_los_github():
    """Si github.com cuenta por dominio, un solo repo propuesto bloquea TODAS
    las candidatas de GitHub durante 180 días (nunca se darían de alta)."""
    historial = {"sugeridas": [
        {"url": "https://github.com/f/prompts.chat", "fecha": "2026-12-30"},
        {"url": "https://vidaextra.com/", "fecha": "2026-12-30"},
    ]}
    claves = df.dominios_sugeridos(historial, hoy=AHORA)
    assert "github.com/f/prompts.chat" in claves
    assert "github.com" not in claves
    assert "vidaextra.com" in claves
    # Otra ruta de github sigue disponible
    assert "github.com/ripienaar/free-for-dev" not in claves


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
                               descartes=[("X", "caída (HTTP 404)")], hoy=AHORA,
                               anadidas=["A"], omitidas=[("B", "ya en FUENTES")])
    assert "🔎 Fuentes candidatas — 30/12/2026" in msg
    assert "2 validadas de 40 revisadas" in msg
    assert "mostrando" not in msg                       # se muestran todas
    assert "✅ Añadidas a scripts/utils/constants_sources.py: 1" in msg
    assert "↷ Omitidas: 1 (ya en FUENTES×1)" in msg
    assert "📰 NOTICIAS TECH (1)" in msg
    assert "🛠 HERRAMIENTAS/DEV (1)" in msg
    assert "🎬 CINE" not in msg                          # sin candidatas de cine
    assert "✔ Añadida:" in msg                          # alta hecha, no «pega tú»
    assert "↷ Omitida (ya en FUENTES):" in msg
    assert "Descartes:" in msg


def test_construir_mensaje_dry_run_y_mostrando():
    candidatas = [{"nombre": "A", "url": "https://a.com/", "categoria": "noticias", "score": 9}]
    msg = df.construir_mensaje(candidatas, validadas=7, revisadas=18,
                               descartes=[], hoy=AHORA, anadidas=["A"], escrito=False)
    assert "7 validadas de 18 revisadas · mostrando 1" in msg
    assert "📝 Se añadirían en scripts/utils/constants_sources.py: 1" in msg
    assert "→ Candidata:" in msg


# ── Alta automática en constants_sources.py ─────────────────────────────────

CONSTANTES_EJEMPLO = '''"""Fuentes de prueba."""

FUENTES = {
    "Xataka": {"url": "https://www.xataka.com/", "tipo": "noticia"},
    "Awesome Meta": {"url": "https://github.com/sindresorhus/awesome",
                     "tipo": "herramienta", "subtipo": "awesome"},
}
'''


def test_cargar_fuentes_archivo(tmp_path):
    path = tmp_path / "constants_sources.py"
    path.write_text(CONSTANTES_EJEMPLO, encoding="utf-8")
    assert set(df.cargar_fuentes_archivo(path)) == {"Xataka", "Awesome Meta"}
    # Archivo inexistente o ilegible → dict vacío (nunca excepción)
    assert df.cargar_fuentes_archivo(tmp_path / "no-existe.py") == {}
    roto = tmp_path / "roto.py"
    roto.write_text("FUENTES = {esto no es python}", encoding="utf-8")
    assert df.cargar_fuentes_archivo(roto) == {}


def test_fuentes_registradas_incluye_la_web(tmp_path):
    """Las fuentes cine solo viven en public/data/fuentes.json → también cuentan."""
    web = tmp_path / "fuentes.json"
    web.write_text(json.dumps({
        "SensaCine Estrenos": {"url": "https://www.sensacine.com/peliculas/estrenos/",
                               "proyecto": "cine"},
        "SoloWeb": {"url": "https://solo-web.com/"},
    }), encoding="utf-8")
    registradas = df.fuentes_registradas(web)
    assert "SensaCine Estrenos" in registradas
    assert "SoloWeb" in registradas
    assert "Xataka" in registradas                    # sigue viniendo de FUENTES


def test_fuentes_registradas_web_roto_no_tumba(tmp_path):
    roto = tmp_path / "fuentes.json"
    roto.write_text("corrupto", encoding="utf-8")
    assert set(df.fuentes_registradas(roto)) == set(df.FUENTES)


def test_insertar_en_constants_anade_y_deduplica(tmp_path, monkeypatch):
    path = tmp_path / "constants_sources.py"
    path.write_text(CONSTANTES_EJEMPLO, encoding="utf-8", newline="\n")
    monkeypatch.setattr(df, "fuentes_registradas", lambda: {
        "SensaCine Estrenos": {"url": "https://www.sensacine.com/peliculas/estrenos/",
                               "proyecto": "cine"},
    })

    candidatas = [
        {"nombre": "Ejemplo Blog", "url": "https://ejemplo-blog.com/",
         "rss": "https://ejemplo-blog.com/feed", "categoria": "noticias"},
        {"nombre": "awesome-nuevo", "url": "https://github.com/otro/awesome-nuevo",
         "categoria": "herramientas", "tipo": "herramienta", "subtipo": "awesome",
         "selector": "article a[href], li a[href]"},
        {"nombre": "Xataka Dos", "url": "https://www.xataka.com/otra",
         "categoria": "noticias"},                    # dominio ya registrado
        {"nombre": "xataka", "url": "https://otro.com/",
         "categoria": "noticias"},                    # nombre ya usado
        {"nombre": "SensaCine", "url": "https://www.sensacine.com",
         "categoria": "cine"},                        # solo en la web
    ]
    anadidas, omitidas = df.insertar_en_constants(candidatas, path=path)

    assert anadidas == ["Ejemplo Blog", "awesome-nuevo"]
    assert dict(omitidas) == {
        "Xataka Dos": "ya en FUENTES",
        "xataka": "nombre ya registrado",
        "SensaCine": "ya en FUENTES",
    }

    fuentes = df.cargar_fuentes_archivo(path)
    assert set(fuentes) == {"Xataka", "Awesome Meta", "Ejemplo Blog", "awesome-nuevo"}
    assert fuentes["Ejemplo Blog"]["rss"] == "https://ejemplo-blog.com/feed"
    assert fuentes["Ejemplo Blog"]["tipo"] == "noticia"
    assert fuentes["awesome-nuevo"]["subtipo"] == "awesome"

    texto = path.read_text(encoding="utf-8")
    assert "# ── 🔎 Descubrimiento automático" in texto
    assert "# 📰 NOTICIAS TECH" in texto              # agrupado por categoría
    assert "# 🛠 HERRAMIENTAS/DEV" in texto
    assert "# 🎬 CINE" not in texto                   # ninguna candidata de cine


def test_insertar_en_constants_dry_run_no_escribe(tmp_path):
    path = tmp_path / "constants_sources.py"
    path.write_text(CONSTANTES_EJEMPLO, encoding="utf-8", newline="\n")
    antes = path.read_bytes()

    anadidas, omitidas = df.insertar_en_constants(
        [{"nombre": "Nuevo", "url": "https://nuevo.com/", "categoria": "noticias"}],
        path=path, escribir=False,
    )
    assert anadidas == ["Nuevo"]
    assert omitidas == []
    assert path.read_bytes() == antes                # el archivo no se toca


def test_insertar_en_constants_preserva_crlf(tmp_path):
    """constants_sources.py usa CRLF: el alta no debe convertirlo todo a LF."""
    path = tmp_path / "constants_sources.py"
    path.write_bytes(b'FUENTES = {\r\n    "A": {"url": "https://a.com/"},\r\n}\r\n')

    anadidas, _ = df.insertar_en_constants(
        [{"nombre": "B", "url": "https://b.com/", "categoria": "noticias"}], path=path)
    assert anadidas == ["B"]

    crudo = path.read_bytes()
    assert crudo.endswith(b"}\r\n")
    assert crudo.count(b"\n") == crudo.count(b"\r\n")   # ningún LF «pelado»
    assert b'"B": {"url": "https://b.com/", "tipo": "noticia"}' in crudo


def test_insertar_en_constants_archivo_roto_no_escribe(tmp_path):
    path = tmp_path / "constants_sources.py"
    path.write_text("esto no es python", encoding="utf-8")
    antes = path.read_bytes()

    anadidas, omitidas = df.insertar_en_constants(
        [{"nombre": "X", "url": "https://x.com/"}], path=path)
    assert anadidas == []
    assert omitidas[0][1] == "no se pudo parsear FUENTES"
    assert path.read_bytes() == antes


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
