"""
test_titulos_noticia.py — Título real del artículo (regla >110 → página).

Un «título» de >110 chars casi siempre es la entradilla/parrafo de la página
(tarjeta envolviendo el <a>, RSS con subtítulo…). Regla:
  - ≤110 → intacto
  - >110 → se sustituye por el título real de la página (h1 → og:title →
    <title> sin sufijo de web) si es válido (15–300 chars)
  - tope duro 150 → corte en palabra + «…»
Además, en el scraper: si el <a> envuelve la tarjeta, se prefiere el heading
interno como título.
"""
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPT_DIR))

from utils import common
from utils.constants_downloadfile import TITULO_LARGO, TITULO_MAX


class _Resp:
    def __init__(self, text: str, status: int = 200):
        self.text = text
        self.status_code = status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


def _fake_get(html: str, status: int = 200):
    def get(url, timeout=None, headers=None):
        return _Resp(html, status)
    return get


# ── extraer_articulo ──────────────────────────────────────────────────────

def test_extraer_articulo_prefiere_h1(monkeypatch):
    html = """<html><head>
        <title>Titular de ejemplo | Mi Web</title>
        <meta property="og:title" content="Titular OG de ejemplo"/>
      </head><body><article>
        <h1>OpenAI lanza GPT-6 para todos los desarrolladores</h1>
        <p>Cuerpo del artículo con el texto completo de la noticia.</p>
      </article></body></html>"""
    monkeypatch.setattr(common.requests, "get", _fake_get(html))
    out = common.extraer_articulo("https://e.com/n")
    assert out["titulo"] == "OpenAI lanza GPT-6 para todos los desarrolladores"
    assert "Cuerpo del artículo" in out["texto"]


def test_extraer_articulo_usa_og_title_sin_h1(monkeypatch):
    html = """<html><head>
        <meta property="og:title" content="Anthropic publica Claude 5 esta semana"/>
        <title>Sin h1 - Mi Web</title>
      </head><body><div>Texto de la noticia publicado hoy.</div></body></html>"""
    monkeypatch.setattr(common.requests, "get", _fake_get(html))
    out = common.extraer_articulo("https://e.com/n")
    assert out["titulo"] == "Anthropic publica Claude 5 esta semana"
    assert "Texto de la noticia" in out["texto"]


def test_extraer_articulo_title_quita_sufijo_web(monkeypatch):
    html = """<html><head>
        <title>GitHub lanza una herramienta nueva de seguridad - GitHub Blog</title>
      </head><body><p>Cuerpo suficientemente largo del artículo.</p></body></html>"""
    monkeypatch.setattr(common.requests, "get", _fake_get(html))
    out = common.extraer_articulo("https://e.com/n")
    assert out["titulo"] == "GitHub lanza una herramienta nueva de seguridad"


def test_extraer_articulo_titulo_invalido_vacio(monkeypatch):
    # <title> demasiado corto tras quitar la web → no parece título
    html = """<html><head><title>Blog | Mi Web</title></head>
      <body><p>Texto del artículo.</p></body></html>"""
    monkeypatch.setattr(common.requests, "get", _fake_get(html))
    assert common.extraer_articulo("https://e.com/n")["titulo"] == ""


def test_extraer_articulo_error_de_red(monkeypatch):
    def boom(url, timeout=None, headers=None):
        raise OSError("sin red")
    monkeypatch.setattr(common.requests, "get", boom)
    assert common.extraer_articulo("https://e.com/n") == {"titulo": "", "texto": ""}
    assert common.extraer_articulo("") == {"titulo": "", "texto": ""}


def test_extraer_texto_articulo_sigue_funcionando(monkeypatch):
    html = "<html><body><article><p>Contenido del artículo.</p></article></body></html>"
    monkeypatch.setattr(common.requests, "get", _fake_get(html))
    assert "Contenido del artículo" in common.extraer_texto_articulo("https://e.com/n")


# ── cortar_titulo / ajustar_titulo ────────────────────────────────────────

def test_cortar_titulo_corto_no_se_toca():
    corto = "OpenAI lanza GPT-6"
    assert common.cortar_titulo(corto) == corto


def test_cortar_titulo_corta_en_palabra():
    largo = ("palabra de ejemplo " * 20).strip()  # ~380 chars
    out = common.cortar_titulo(largo)
    assert len(out) <= TITULO_MAX
    assert out.endswith("…")
    # no corta a mitad de palabra: lo anterior a «…» termina en espacio limpio
    assert not out[:-1].endswith((" ", ","))
    assert out[:-1].split(" ")[-1] in largo  # la última palabra existe entera


def test_ajustar_titulo_corto_intacto():
    assert common.ajustar_titulo("Titular corto de noticia", "Otro titular") == (
        "Titular corto de noticia", False)


def test_ajustar_titulo_largo_se_sustituye_por_el_de_la_pagina():
    guardado = "Noticias·28 dic 2026" + "Entradilla larga de la tarjeta " * 4
    pagina = "Perplexity Academy: Practical AI skills, a few minutes at a time"
    nuevo, de_pagina = common.ajustar_titulo(guardado, pagina)
    assert nuevo == pagina
    assert de_pagina is True


def test_ajustar_titulo_largo_sin_pagina_se_corta():
    guardado = "Título con subtítulo demasiado largo " * 5
    nuevo, de_pagina = common.ajustar_titulo(guardado, "")
    assert de_pagina is False
    assert len(nuevo) <= TITULO_MAX
    assert nuevo.endswith("…")


def test_ajustar_titulo_pagina_invalida_no_se_usa():
    guardado = "x" * 130
    # página vacía / demasiado corta / párrafo de >300 → se conserva el guardado
    for pagina in ("", "corta", "p" * 320):
        nuevo, de_pagina = common.ajustar_titulo(guardado, pagina)
        assert de_pagina is False
        assert nuevo.startswith("xxx")


def test_ajustar_titulo_pagina_larga_se_corta_a_titulo_max():
    guardado = "y" * 130
    pagina = "z" * 200
    nuevo, de_pagina = common.ajustar_titulo(guardado, pagina)
    assert de_pagina is True
    assert len(nuevo) <= TITULO_MAX


def test_umbrales_de_la_regla():
    assert TITULO_LARGO == 110
    assert TITULO_MAX == 150
    assert TITULO_LARGO < TITULO_MAX


# ── Scraper: heading interno en la tarjeta ────────────────────────────────

def test_extraer_noticias_prefiere_heading_interno():
    from scrapers.scraper_base import WebExtractor
    from utils.constants_downloadfile import SELECTOR_KEY

    html = """<html><body>
      <a href="/blog/openai-lanza-gpt6">
        <h2>OpenAI lanza GPT-6</h2>
        <p>Entradilla larguísima con todos los detalles del artículo que no
        deberían usarse nunca como título de la noticia enviada a Telegram.</p>
      </a>
    </body></html>"""
    items = WebExtractor().extraer_noticias(
        html, "Ejemplo", "https://example.com/blog", {SELECTOR_KEY: "a[href*='/blog/']"})
    assert len(items) == 1
    assert items[0]["titulo"] == "OpenAI lanza GPT-6"
    assert items[0]["enlace"] == "https://example.com/blog/openai-lanza-gpt6"


def test_extraer_noticias_href_desde_ancestro():
    from scrapers.scraper_base import WebExtractor
    from utils.constants_downloadfile import SELECTOR_KEY

    # selector que apunta al heading (sin href propio) → el <a> es el padre
    html = """<html><body><h2><a href="/news/anthropic-lanza-claude-5">
      Anthropic lanza Claude 5</a></h2></body></html>"""
    items = WebExtractor().extraer_noticias(
        html, "Ejemplo", "https://example.com", {SELECTOR_KEY: "h2 a"})
    assert len(items) == 1
    assert items[0]["enlace"] == "https://example.com/news/anthropic-lanza-claude-5"
    assert items[0]["titulo"] == "Anthropic lanza Claude 5"


def test_extraer_noticias_sin_heading_recorta_a_titulo_max():
    from scrapers.scraper_base import WebExtractor
    from utils.constants_downloadfile import SELECTOR_KEY

    parrafo = "OpenAI publica detalles " * 12  # >150 chars, sin heading
    html = f'<html><body><a href="/blog/x">{parrafo}</a></body></html>'
    items = WebExtractor().extraer_noticias(
        html, "Ejemplo", "https://example.com", {SELECTOR_KEY: "a[href*='/blog/']"})
    assert len(items) == 1
    assert len(items[0]["titulo"]) <= TITULO_MAX
    assert items[0]["titulo"].endswith("…")
