"""Tests: cursos gratuitos de IA (scraper + sección del report de herramientas)."""
from pathlib import Path

from scripts.ai_tools_generator import (
    _norm_url,
    build_daily_message,
    format_course_message,
    select_courses_from_db,
)
from scripts.scrapers import scrape_ai_courses as scraper

SCRIPT_DIR = Path(__file__).resolve().parent.parent


def _course(**overrides):
    base = {
        "titulo": "Free AI Essentials",
        "enlace": "https://example.com/courses/ai-essentials",
        "descripcion": "Learn the basics of AI with hands-on labs.",
        "fuente": "Example Academy",
        "certificado": True,
        "tipo_cert": "cert",
        "gratis": True,
        "_source_type": "test",
        "ts": "2026-12-10T00:00:00",
    }
    base.update(overrides)
    return base


class TestScraperHelpers:
    def test_normalize_url_strips_www_query_slash(self):
        assert scraper.normalize_url("https://www.Example.com/a/?x=1#f") == "example.com/a"

    def test_make_course_valida_campos(self):
        c = scraper.make_course(
            "Intro to AI",
            "https://example.com/course",
            "Test",
            certificado=True,
            tipo_cert="badge",
        )
        assert c is not None
        assert c["titulo"] == "Intro to AI"
        assert c["certificado"] is True
        assert c["tipo_cert"] == "badge"
        assert c["gratis"] is True

    def test_make_course_descarta_urls_invalidas(self):
        assert scraper.make_course("Titulo valido aqui", "", "X") is None
        assert scraper.make_course("ok", "ftp://x.com/a", "X") is None
        assert scraper.make_course("", "https://x.com/a", "X") is None

    def test_detect_cert_badge_y_cert(self):
        assert scraper.detect_cert("Completion badge included") == (True, "badge")
        assert scraper.detect_cert("shareable certificate") == (True, "cert")
        assert scraper.detect_cert("self paced videos")[0] is False

    def test_looks_like_ai_y_free(self):
        assert scraper.looks_like_ai("Machine learning course")
        assert scraper.looks_like_ai("Curso de inteligencia artificial")
        assert not scraper.looks_like_ai("How to knit socks")
        assert scraper.looks_like_free("Free enrollment")
        assert scraper.looks_like_free("Gratis para empezar")

    def test_dedup_courses_por_url_prefiere_certificado(self):
        a = _course(certificado=False, enlace="https://example.com/c?a=1")
        b = _course(certificado=True, enlace="https://example.com/c?b=2")
        out = scraper.dedup_courses([a, b])
        assert len(out) == 1
        assert out[0]["certificado"] is True

    def test_merge_with_existing_cap_y_gratis(self, tmp_path):
        path = tmp_path / "ai_courses.json"
        old = [_course(enlace="https://old.example.com/x", titulo="Old Course")]
        path.write_text(__import__("json").dumps(old), encoding="utf-8")
        new = [
            _course(enlace="https://new.example.com/y", titulo="New Course"),
            _course(enlace="https://paid.example.com/z", titulo="Paid", gratis=False),
        ]
        merged = scraper.merge_with_existing(new, path=path)
        urls = {_norm_url(c["enlace"]) for c in merged}
        assert _norm_url("https://old.example.com/x") in urls
        assert _norm_url("https://new.example.com/y") in urls
        assert all(c.get("gratis", True) for c in merged)

    def test_awesome_pairs_extrae_md_y_bare_urls(self):
        md = """
        ### UC Berkeley LLM Agents
        - **Course site:** http://rdi.berkeley.edu/llm-agents/f24
        * [Stanford CS229](https://cs229.stanford.edu/) | notes
        """
        pairs = scraper._awesome_pairs(md)
        urls = {u for _, u in pairs}
        assert "http://rdi.berkeley.edu/llm-agents/f24" in urls
        assert "https://cs229.stanford.edu/" in urls


class TestSelectCourses:
    def test_no_recicla_urls_enviadas(self):
        courses = [
            _course(enlace="https://a.com/1", titulo="A"),
            _course(enlace="https://b.com/2", titulo="B"),
        ]
        sent = ["https://a.com/1"]
        out = select_courses_from_db(courses, sent, count=3)
        assert len(out) == 1
        assert _norm_url(out[0]["enlace"]) == "b.com/2"

    def test_no_duplica_dentro_del_lote(self):
        courses = [
            _course(enlace="https://a.com/1", titulo="A1"),
            _course(enlace="https://a.com/1?ref=2", titulo="A2"),
            _course(enlace="https://b.com/2", titulo="B"),
        ]
        out = select_courses_from_db(courses, [], count=5)
        urls = [_norm_url(c["enlace"]) for c in out]
        assert len(urls) == len(set(urls))

    def test_prefiere_certificados_y_variedad_fuente(self):
        courses = [
            _course(enlace="https://a.com/1", titulo="SinCert A", fuente="X", certificado=False),
            _course(enlace="https://b.com/2", titulo="Cert B", fuente="Y", certificado=True),
            _course(enlace="https://c.com/3", titulo="Cert C", fuente="Z", certificado=True),
        ]
        out = select_courses_from_db(courses, [], count=2)
        assert len(out) == 2
        assert all(c["certificado"] for c in out)
        assert len({c["fuente"] for c in out}) == 2

    def test_devuelve_vacio_si_todo_enviado(self):
        courses = [_course()]
        assert select_courses_from_db(courses, ["https://example.com/courses/ai-essentials"], count=3) == []


class TestFormatAndMessage:
    def test_format_course_message_cert(self):
        msg = format_course_message(_course(certificado=True, tipo_cert="cert"), 1)
        assert msg.startswith("1. 🎓 *Free AI Essentials* — 🎓 con certificado · Example Academy")
        assert "🔗 https://example.com/courses/ai-essentials" in msg

    def test_format_course_message_sin_cert(self):
        msg = format_course_message(_course(certificado=False, tipo_cert="none"), 2)
        assert "📚 sin certificado" in msg
        assert msg.startswith("2. ")

    def test_format_course_message_badge(self):
        msg = format_course_message(_course(certificado=True, tipo_cert="badge"), 1)
        assert "🏅 con badge" in msg

    def test_build_daily_message_incluye_seccion_cursos(self):
        msg = build_daily_message(
            [{"cat": "ai", "tool": "X", "url": "", "flujo": "a", "combinaciones": []}],
            skills=None,
            blog_resources=None,
            courses=[_course()],
        )
        assert "🎓 *CURSOS GRATUITOS DE IA*" in msg
        assert "Free AI Essentials" in msg
        assert "🎓 1 cursos (1 con cert)" in msg

    def test_build_daily_message_sin_cursos_no_muestra_seccion(self):
        msg = build_daily_message(
            [{"cat": "ai", "tool": "X", "url": "", "flujo": "a", "combinaciones": []}],
            skills=None,
            blog_resources=None,
            courses=None,
        )
        assert "CURSOS GRATUITOS" not in msg

    def test_history_default_incluye_sent_courses(self):
        from scripts.ai_tools_generator import _history_default

        assert "sent_courses" in _history_default()
        assert _history_default()["sent_courses"] == []


class TestOracleMyLearn:
    def test_parse_oracle_search_filtra_free_y_ai(self):
        payload = {
            "hits": {
                "hits": [
                    {
                        "_source": {
                            "dl.item.name": "Become an Oracle Agentic AI Foundations Associate",
                            "dl.item.id": 163679,
                            "dl.item.type": "Learning Path",
                            "dl.item.is_free": 1,
                            "dl.item.tags": ["#certification", "#free"],
                            "dl.item.badgeId": "",
                            "dl.item.description": "Learn agentic AI with Oracle.",
                        }
                    },
                    {
                        "_source": {
                            "dl.item.name": "Paid AI Course",
                            "dl.item.id": 1,
                            "dl.item.type": "Course",
                            "dl.item.is_free": 0,
                            "dl.item.tags": ["#paid"],
                            "dl.item.description": "AI stuff",
                        }
                    },
                    {
                        "_source": {
                            "dl.item.name": "Oracle Fusion HCM Payroll Setup",
                            "dl.item.id": 2,
                            "dl.item.type": "Course",
                            "dl.item.is_free": 1,
                            "dl.item.tags": ["#free"],
                            "dl.item.description": "Configure payroll for HR",
                        }
                    },
                ]
            }
        }
        items = scraper.parse_oracle_search(payload)
        assert len(items) == 1
        c = items[0]
        assert "163679" in c["enlace"]
        assert c["enlace"].startswith("https://mylearn.oracle.com/ou/learning-path/")
        assert c["certificado"] is True
        assert c["tipo_cert"] == "cert"
        assert c["gratis"] is True
        assert c["fuente"] == "Oracle MyLearn"

    def test_parse_oracle_search_url_course_vs_path(self):
        payload = {
            "hits": {
                "hits": [
                    {
                        "_source": {
                            "dl.item.name": "Using OCI Generative AI to Generate Insights",
                            "dl.item.id": 156619,
                            "dl.item.type": "Course",
                            "dl.item.is_free": 1,
                            "dl.item.tags": ["#free"],
                            "dl.item.badgeId": "",
                            "dl.item.description": "Generative AI on OCI",
                        }
                    }
                ]
            }
        }
        items = scraper.parse_oracle_search(payload)
        assert len(items) == 1
        assert "/ou/course/" in items[0]["enlace"]
        assert items[0]["enlace"].endswith("/156619")

    def test_oracle_is_free_detecta_tags(self):
        assert scraper._oracle_is_free({"dl.item.tags": ["#free"], "dl.item.is_free": 0})
        assert scraper._oracle_is_free({"dl.item.tags": [], "dl.item.is_free": 1})
        assert not scraper._oracle_is_free({"dl.item.tags": ["#paid"], "dl.item.is_free": 1})
        assert not scraper._oracle_is_free({"dl.item.tags": [], "dl.item.is_free": 0})
