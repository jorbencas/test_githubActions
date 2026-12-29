"""
test_send_telegram_mensajes.py — Formato del reporte tech (send_telegram.py):

Los mensajes usan parse_mode HTML: el título va en <b> y la noticia es un
<a href> azul clicable (nunca «Abrir noticia(url)» en crudo). Variante en
texto plano como fallback si Telegram rechaza el HTML.

Incluye el resumen IA local (Ollama) entre título y enlace, la selección
de pendientes compartida con `--check-pending` y el propio preflight.
"""
import asyncio
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPT_DIR))

from publishers.send_telegram import (
    VOICE_MAX_CHARS_IDIOMA,
    VOICE_MAX_POR_IDIOMA,
    _limitar_oraciones,
    construir_mensaje_noticia,
    hoy_ya_se_envio_voz,
    marcar_voz_enviada,
    obtener_timestamp_ultimo_audio,
)


def test_mensaje_noticia_es_anchor_html():
    html, _plano = construir_mensaje_noticia(
        "OpenAI lanza GPT-6", "https://example.com/news")
    assert '<b>OpenAI lanza GPT-6</b>' in html
    assert '<a href="https://example.com/news">Abrir noticia</a>' in html
    assert "Abrir noticia (" not in html
    assert "](https://" not in html  # sin sintaxis Markdown


def test_mensaje_noticia_escapa_titulo_y_url():
    html, _plano = construir_mensaje_noticia(
        'Titular <b> & "comillas"', "https://e.com/?a=1&b=2")
    assert "&lt;b&gt;" in html
    assert "<b> &amp;" not in html          # el <b> interno NO queda crudo
    assert "&amp;b=2" in html               # & de la URL escapado en href
    assert '"comillas"' not in html         # comillas escapadas


def test_mensaje_noticia_variante_plano():
    _html, plano = construir_mensaje_noticia("Título", "https://e.com/x")
    assert plano == "💻 Título\n\nhttps://e.com/x"
    assert "<" not in plano


def test_mensaje_noticia_titulo_vacio():
    html, plano = construir_mensaje_noticia("", "https://e.com/x")
    assert 'href="https://e.com/x"' in html
    assert plano.endswith("https://e.com/x")


def test_limitar_oraciones_por_numero():
    oraciones = [f"Titular número {i}" for i in range(100)]
    out = _limitar_oraciones(oraciones)
    assert len(out) == VOICE_MAX_POR_IDIOMA
    assert out[0] == oraciones[0]


def test_limitar_oraciones_por_caracteres():
    # Cada título ~100 chars → el tope de chars corta antes que el de nº
    oraciones = ["x" * 100 for _ in range(VOICE_MAX_POR_IDIOMA)]
    out = _limitar_oraciones(oraciones)
    total = sum(len(t) for t in out) + 2 * max(0, len(out) - 1)
    assert total <= VOICE_MAX_CHARS_IDIOMA
    assert len(out) >= 1


def test_limitar_oraciones_vacia():
    assert _limitar_oraciones([]) == []


def test_estado_voz_marcar_y_leer(tmp_path, monkeypatch):
    import publishers.send_telegram as st

    monkeypatch.setattr(st, "VOICE_SENT_LOG", str(tmp_path / "telegram_voice_sent.json"))
    assert hoy_ya_se_envio_voz() is False
    assert obtener_timestamp_ultimo_audio() is None

    marcar_voz_enviada(["Titular A", "Titular B"])
    assert hoy_ya_se_envio_voz() is True
    ts = obtener_timestamp_ultimo_audio()
    assert ts is not None

    # Re-marcar conserva el resto del estado
    marcar_voz_enviada(["Otro"])
    datos = st._leer_estado_voz()
    assert datos["news_count"] == 1
    assert datos["news_titles"] == ["Otro"]


# ── Resumen Ollama en el mensaje ──────────────────────────────────────────

def test_mensaje_noticia_con_resumen():
    html, plano = construir_mensaje_noticia(
        "OpenAI lanza GPT-6", "https://example.com/news",
        "Resumen <b>con tags</b> y & ampersand.")
    assert "<b>OpenAI lanza GPT-6</b>" in html
    # el resumen va escapado entre título y enlace
    assert "Resumen &lt;b&gt;con tags&lt;/b&gt; y &amp; ampersand." in html
    assert html.index("<b>OpenAI") < html.index("Resumen") < html.index("<a href")
    assert '<a href="https://example.com/news">Abrir noticia</a>' in html
    # el plano conserva el resumen sin HTML
    assert plano == ("💻 OpenAI lanza GPT-6\n\n"
                     "Resumen <b>con tags</b> y & ampersand.\n\n"
                     "https://example.com/news")


def test_mensaje_noticia_resumen_vacio_es_el_formato_actual():
    esperado = construir_mensaje_noticia("Título", "https://e.com/x")
    assert construir_mensaje_noticia("Título", "https://e.com/x", "") == esperado
    assert construir_mensaje_noticia("Título", "https://e.com/x", "   ") == esperado


# ── Pendientes compartidos (envío + --check-pending) ──────────────────────

def test_recopilar_pendientes_filtros(tmp_path, monkeypatch):
    import publishers.send_telegram as st
    from utils.cache import CacheManager, FileCache

    monkeypatch.setattr(st, "CACHE",
                        CacheManager(FileCache(str(tmp_path / "sent.json")), ttl_hours=168))
    # sin red en el test: enlaces vivos por construcción
    monkeypatch.setattr(st, "filtrar_disponibles",
                        lambda items, campo="enlace": (list(items), []))

    ahora = datetime.now()
    historial = [
        {"titulo": "Nueva", "enlace": "https://e.com/nueva",
         "ts": ahora.isoformat(), "fecha_publicacion": ""},
        {"titulo": "Ya enviada", "enlace": "https://e.com/enviada",
         "ts": ahora.isoformat(), "fecha_publicacion": ""},
        {"titulo": "Scrape viejo", "enlace": "https://e.com/scrape",
         "ts": (ahora - timedelta(hours=30)).isoformat(), "fecha_publicacion": ""},
        {"titulo": "Publicada vieja", "enlace": "https://e.com/pub",
         "ts": ahora.isoformat(), "fecha_publicacion": "01/01/2020"},
        {"titulo": "Vídeo", "enlace": "https://e.com/vid",
         "ts": ahora.isoformat(), "fecha_publicacion": "", "id_video": "abc"},
    ]
    st.CACHE.mark_sent("https://e.com/enviada")

    pendientes = st.recopilar_pendientes(historial, 10)
    assert [n["titulo"] for n in pendientes] == ["Nueva"]
    assert st.recopilar_pendientes(historial, 0) == []


def test_check_pending_escribe_output_sin_tocar_archivos(tmp_path, monkeypatch):
    """--check-pending: pending=N en GITHUB_OUTPUT y cero efectos secundarios."""
    import publishers.send_telegram as st
    from utils.cache import CacheManager, FileCache

    carpeta = tmp_path / "files"
    carpeta.mkdir()
    historial_path = carpeta / st.NOTICIAS_FILENAME
    datos = [{"titulo": "Nueva", "enlace": "", "ts": datetime.now().isoformat(),
              "fecha_publicacion": ""}]
    historial_path.write_text(json.dumps(datos), encoding="utf-8")

    sent_path = tmp_path / "telegram_sent.json"
    monkeypatch.setattr(st, "CONFIG", {"FOLDER": str(carpeta)})
    monkeypatch.setattr(st, "CACHE",
                        CacheManager(FileCache(str(sent_path)), ttl_hours=168))
    monkeypatch.setattr(st, "filtrar_disponibles",
                        lambda items, campo="enlace": (list(items), []))
    gh_out = tmp_path / "github_output.txt"
    monkeypatch.setenv("GITHUB_OUTPUT", str(gh_out))
    monkeypatch.setattr(sys, "argv", ["send_telegram", "--check-pending"])

    asyncio.run(st.run())

    assert gh_out.read_text(encoding="utf-8") == "pending=1\n"
    assert not sent_path.exists()  # la caché de enviados no se crea/toca
    assert json.loads(historial_path.read_text(encoding="utf-8")) == datos


def test_check_pending_historial_vacio(tmp_path, monkeypatch):
    import publishers.send_telegram as st
    from utils.cache import CacheManager, FileCache

    carpeta = tmp_path / "files"
    carpeta.mkdir()
    monkeypatch.setattr(st, "CONFIG", {"FOLDER": str(carpeta)})
    monkeypatch.setattr(st, "CACHE",
                        CacheManager(FileCache(str(tmp_path / "sent.json")), ttl_hours=168))
    gh_out = tmp_path / "github_output.txt"
    monkeypatch.setenv("GITHUB_OUTPUT", str(gh_out))
    monkeypatch.setattr(sys, "argv", ["send_telegram", "--check-pending"])

    asyncio.run(st.run())

    assert gh_out.read_text(encoding="utf-8") == "pending=0\n"


# ── resumir_noticia_ollama ────────────────────────────────────────────────

def _resp(payload: bytes):
    class _Resp:
        def read(self):
            return payload

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False
    return _Resp()


def test_resumir_noticia_ollama_ok(monkeypatch):
    import urllib.request
    from utils import common

    monkeypatch.delenv("OLLAMA_DISABLED", raising=False)
    monkeypatch.setenv("OLLAMA_URL", "http://ollama.test:11434")
    monkeypatch.setattr(common, "extraer_texto_articulo",
                        lambda url, max_chars=4000: "Texto del artículo.")

    def fake_urlopen(req, timeout=None):
        url = req.full_url if hasattr(req, "full_url") else req
        if str(url).endswith("/api/tags"):
            return _resp(b"{}")
        return _resp(json.dumps({"response": "  Resumen generado.  "}).encode())

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    out = common.resumir_noticia_ollama(
        {"titulo": "Título", "fuente": "Fuente", "enlace": "https://e.com/x"})
    assert out == "Resumen generado."


def test_resumir_noticia_ollama_trunca_a_255(monkeypatch):
    import urllib.request
    from utils import common

    monkeypatch.delenv("OLLAMA_DISABLED", raising=False)
    monkeypatch.setenv("OLLAMA_URL", "http://ollama.test:11434")
    monkeypatch.setattr(common, "extraer_texto_articulo",
                        lambda url, max_chars=4000: "Texto.")

    largo = "palabra " * 60  # > 255 chars

    def fake_urlopen(req, timeout=None):
        url = req.full_url if hasattr(req, "full_url") else req
        if str(url).endswith("/api/tags"):
            return _resp(b"{}")
        return _resp(json.dumps({"response": largo}).encode())

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    out = common.resumir_noticia_ollama(
        {"titulo": "T", "fuente": "F", "enlace": "https://e.com/x"})
    assert out is not None and len(out) <= 255


def test_resumir_noticia_ollama_sin_servidor(monkeypatch):
    import urllib.request
    from utils import common

    monkeypatch.delenv("OLLAMA_DISABLED", raising=False)
    monkeypatch.setenv("OLLAMA_URL", "http://ollama.test:11434")

    def down(req, timeout=None):
        raise OSError("sin servidor")

    monkeypatch.setattr(urllib.request, "urlopen", down)
    assert common.resumir_noticia_ollama(
        {"titulo": "T", "fuente": "F", "enlace": "https://e.com/x"}) is None


def test_resumir_noticia_ollama_desactivado(monkeypatch):
    from utils import common

    monkeypatch.setenv("OLLAMA_DISABLED", "1")
    # ni siquiera se intenta conectar
    assert common.resumir_noticia_ollama(
        {"titulo": "T", "fuente": "F", "enlace": "https://e.com/x"}) is None


# ── Envío: el título se verifica contra la web del artículo ───────────────

def test_envio_corrige_titulo_largo_y_persiste(tmp_path, monkeypatch):
    """Título >110 (parrafo/entradilla) → se sustituye por el de la página,
    se traduce, se recorta a 150 y se guarda en el histórico."""
    import publishers.send_telegram as st
    from utils.cache import CacheManager, FileCache

    carpeta = tmp_path / "files"
    carpeta.mkdir()
    titulo_largo = "Noticias·28 dic 2026" + "Entradilla de la tarjeta " * 5  # >110
    item = {"titulo": titulo_largo, "enlace": "https://e.com/n",
            "ts": datetime.now().isoformat(), "fecha_publicacion": ""}
    historial_path = carpeta / st.NOTICIAS_FILENAME
    historial_path.write_text(json.dumps([item]), encoding="utf-8")

    monkeypatch.setattr(st, "CONFIG", {"FOLDER": str(carpeta),
                                       "TELEGRAM_TOKEN": "t",
                                       "TELEGRAM_CHAT_ID": "c"})
    monkeypatch.setattr(st, "CACHE",
                        CacheManager(FileCache(str(tmp_path / "sent.json")), ttl_hours=168))
    monkeypatch.setattr(st, "filtrar_disponibles",
                        lambda items, campo="enlace": (list(items), []))
    monkeypatch.setattr(st, "extraer_articulo",
                        lambda url, **kw: {"titulo": "OpenAI lanza GPT-6",
                                           "texto": "cuerpo de la noticia"})

    async def _traducir(titulo, client):
        return titulo  # simulamos «ya está en español»
    monkeypatch.setattr(st, "traducir_titulo", _traducir)
    monkeypatch.setattr(st, "resumir_noticia_ollama",
                        lambda n, texto=None: "OpenAI lanza GPT-6 para todos.")
    enviados = []
    monkeypatch.setattr(
        st, "enviar_mensaje",
        lambda texto, chat_id, token, reply_markup=None, texto_plano=None:
        (enviados.append(texto) or True))
    monkeypatch.setattr(st, "hoy_ya_se_envio_voz", lambda: True)  # sin TTS
    monkeypatch.setattr(sys, "argv", ["send_telegram", "--max-items", "1"])

    asyncio.run(st.run())

    # el mensaje lleva el título real, no la entradilla
    assert enviados and "OpenAI lanza GPT-6" in enviados[0]
    assert titulo_largo not in enviados[0]
    # …y el resumen, y el enlace
    assert "OpenAI lanza GPT-6 para todos." in enviados[0]
    assert '<a href="https://e.com/n">Abrir noticia</a>' in enviados[0]

    guardado = json.loads(historial_path.read_text(encoding="utf-8"))
    assert guardado[0]["titulo"] == "OpenAI lanza GPT-6"
    assert guardado[0]["traducido"] is True
    assert guardado[0]["resumen"] == "OpenAI lanza GPT-6 para todos."


def test_envio_titulo_corto_no_consulta_la_pagina(tmp_path, monkeypatch):
    """Título ≤110 sin resumen cacheado: solo se descarga para el resumen
    (el título no se toca)."""
    import publishers.send_telegram as st
    from utils.cache import CacheManager, FileCache

    carpeta = tmp_path / "files"
    carpeta.mkdir()
    titulo = "OpenAI lanza GPT-6 para todos"
    item = {"titulo": titulo, "enlace": "https://e.com/n", "traducido": True,
            "ts": datetime.now().isoformat(), "fecha_publicacion": ""}
    historial_path = carpeta / st.NOTICIAS_FILENAME
    historial_path.write_text(json.dumps([item]), encoding="utf-8")

    monkeypatch.setattr(st, "CONFIG", {"FOLDER": str(carpeta),
                                       "TELEGRAM_TOKEN": "t",
                                       "TELEGRAM_CHAT_ID": "c"})
    monkeypatch.setattr(st, "CACHE",
                        CacheManager(FileCache(str(tmp_path / "sent.json")), ttl_hours=168))
    monkeypatch.setattr(st, "filtrar_disponibles",
                        lambda items, campo="enlace": (list(items), []))
    llamadas = []

    def _fake_articulo(url, **kw):
        llamadas.append(url)
        return {"titulo": "NO DEBERIA USARSE", "texto": "cuerpo"}
    monkeypatch.setattr(st, "extraer_articulo", _fake_articulo)
    monkeypatch.setattr(st, "resumir_noticia_ollama",
                        lambda n, texto=None: "Resumen corto.")
    enviados = []
    monkeypatch.setattr(
        st, "enviar_mensaje",
        lambda texto, chat_id, token, reply_markup=None, texto_plano=None:
        (enviados.append(texto) or True))
    monkeypatch.setattr(st, "hoy_ya_se_envio_voz", lambda: True)
    monkeypatch.setattr(sys, "argv", ["send_telegram", "--max-items", "1"])

    asyncio.run(st.run())

    assert llamadas == ["https://e.com/n"]  # un solo GET (para el resumen)
    assert titulo in enviados[0]
    assert "NO DEBERIA USARSE" not in enviados[0]
    guardado = json.loads(historial_path.read_text(encoding="utf-8"))
    assert guardado[0]["titulo"] == titulo  # intacto
