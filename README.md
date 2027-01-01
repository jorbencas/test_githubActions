<div align="center">

# 🛰️ test_githubActions

**Tech Automation Ecosystem**

![Python](https://img.shields.io/badge/python-3.11-3776AB?style=for-the-badge&logo=python&logoColor=white)
![License](https://img.shields.io/github/license/jorbencas/test_githubActions?style=for-the-badge)
![Tests](https://img.shields.io/github/actions/workflow/status/jorbencas/test_githubActions/tests.yml?branch=master&style=for-the-badge&label=Tests&logo=github)
![Surge](https://img.shields.io/badge/Surge-Live-00ADD8?style=for-the-badge&logo=vercel&label=Dashboard)
![Scraper](https://img.shields.io/github/actions/workflow/status/jorbencas/test_githubActions/scraper_workflow.yml?branch=master&style=for-the-badge&label=Scraper&logo=github)
![Scrape](https://img.shields.io/github/actions/workflow/status/jorbencas/test_githubActions/scrape_all_workflow.yml?branch=master&style=for-the-badge&label=Scrape%201h&logo=github)
![Resources](https://img.shields.io/github/actions/workflow/status/jorbencas/test_githubActions/daily_resources.yml?branch=master&style=for-the-badge&label=Resources&logo=github)
![Email](https://img.shields.io/github/actions/workflow/status/jorbencas/test_githubActions/send_email_workflow.yml?branch=master&style=for-the-badge&label=Email&logo=github)
![Telegram](https://img.shields.io/github/actions/workflow/status/jorbencas/test_githubActions/send_telegram_workflow.yml?branch=master&style=for-the-badge&label=Telegram&logo=github)
![AI Tools](https://img.shields.io/github/actions/workflow/status/jorbencas/test_githubActions/daily_content.yml?branch=master&style=for-the-badge&label=AI%20Tools&logo=github)
![Tips](https://img.shields.io/github/actions/workflow/status/jorbencas/test_githubActions/daily_content.yml?branch=master&style=for-the-badge&label=Tips&logo=github)
<!-- DYNAMIC_BADGES_START -->
![Noticias](https://img.shields.io/badge/Noticias-57.949-3b82f6?style=for-the-badge&logo=newsblur&logoColor=white)
![Fuentes](https://img.shields.io/badge/Fuentes-260-8b5cf6?style=for-the-badge&logo=newsblur&logoColor=white)
![Herramientas](https://img.shields.io/badge/Herramientas-200-10b981?style=for-the-badge&logo=newsblur&logoColor=white)
![Actualizado](https://img.shields.io/badge/Actualizado-01/01/2027-f59e0b?style=for-the-badge&logo=newsblur&logoColor=white)
<!-- DYNAMIC_BADGES_END -->

Ecosistema de automatización tech que ejecuta **17 workflows de GitHub Actions** formando un pipeline de contenido completamente automatizado. Recolecta de **757 fuentes** (158 canales YouTube, 265 feeds RSS, 344 sitios de web scraping; 219 marcadas como herramientas, con 127 GitHub Topics), procesa con **IA (Gemini)** y distribuye contenido a múltiples canales según el campo `tipo` de cada fuente.

**[🚀 Landing Page](http://jorbencasdownloaderdocument.surge.sh)** · **[📖 Blog: Tech Pulse](https://blog-jorbencas.vercel.app/proyectos/tech-pulse-dashboard)** · **[🔧 Instalación](https://blog-jorbencas.vercel.app/posts/instalacion-tech-pulse)**

</div>

---

## 📋 Overview

> **[📖 Leer más en el blog](https://blog-jorbencas.vercel.app/proyectos/tech-pulse-dashboard)** — Explicación detallada de la arquitectura y decisiones de diseño.

| Fase | Descripción | Frecuencia | Blog |
|------|-------------|------------|------|
| 🌐 **Scraping** | Recolección de datos de 757 fuentes | Cada hora | [📖](https://blog-jorbencas.vercel.app/posts/instalacion-tech-pulse) |
| 🤖 **IA** | Procesamiento con Gemini (resúmenes, traducción) | En cada scraping | [📖](https://blog-jorbencas.vercel.app/proyectos/tech-pulse-dashboard) |
| 📤 **Publicación** | Distribución multicanal (Email, Telegram, report img) | Diario / cada 30min / estrenos cada 15min | [📖](https://blog-jorbencas.vercel.app/proyectos/tech-pulse-dashboard) |
| 💡 **Tips** | Contenido generado con IA (718 tips, 73 categorías) | Cada 3 horas | [📖](https://blog-jorbencas.vercel.app/proyectos/tech-pulse-dashboard) |
| 🛠️ **Herramientas** | Auto-detección de herramientas IA (166 categorías) | Cada 3 horas | [📖](https://blog-jorbencas.vercel.app/proyectos/tech-pulse-dashboard) |

### Routing por `tipo` → 3 reports de Telegram

Cada fuente de `FUENTES` puede llevar un campo `tipo` que decide **qué scraper la procesa** y **en qué report de Telegram acaba**:

| `tipo` | Scraper | Report Telegram | Cadencia |
|---|---|---|---|
| `noticia` (o sin `tipo`) | `scrape_news.py` | **report tech** (`send_telegram.py`) | cada 30 min |
| `herramienta` | `scrape_tools.py` | **Report herramientas** (`ai_tools_generator.py`) | cada 3 h |
| — (no sale de `FUENTES`) | — | **report tips** (`tips_generator.py`) | cada 3 h |

- `scrape_news.py` **excluye** `tipo == "herramienta"` → `noticias_historico.json` → report tech
- `scrape_tools.py` **solo incluye** `tipo == "herramienta"` → `herramientas.json` → Report herramientas
- `tips_generator.py` **no lee `FUENTES`** → `concepts_database` + antipatterns + pool → report tips
- `check_disponibilidad.py` solo comprueba fuentes **no** herramienta

---

## 🌐 Gestor de Fuentes (web)

La web ([jorbencasdownloaderdocument.surge.sh](http://jorbencasdownloaderdocument.surge.sh)) es un **visor de solo lectura** de las fuentes de scraping de una sola página:

| Función | Detalle |
|---------|---------|
| 📋 **Lista agrupada** | Las 766 fuentes de `public/data/fuentes.json` en **secciones colapsables por proyecto** (📰 Noticias tech, 🛠 Herramientas/dev, 🎬 Películas/series, 📚 Otros) con conteo y % por grupo |
| 🔍 **Búsqueda y filtros** | Sidebar con buscador (nombre/URL/selector), filtros por proyecto y tipo con conteos en vivo, «solo con RSS» y «solo quick» |
| ↕ **Ordenación** | Nombre A→Z / Z→A, tipo (web · rss · yt…) o «con enlace primero» |
| 🗂 **Vistas** | Tabla ⇄ tarjetas + **modal de detalle** por fuente (todos los campos, abrir y copiar enlace) |
| 🔄 **Auto-sync** | Los cambios en `scripts/utils/constants_sources.py` regeneran el snapshot y la web se despliega sola (workflow `fuentes_snapshot`) |
| 🌗 **Tema** | Dark/light con preferencia guardada |

**Flujo de cambios:** edita `FUENTES` en `scripts/utils/constants_sources.py` → push → el workflow `fuentes_snapshot` regenera `public/data/fuentes.json` (conservando las fuentes cine que solo viven en la web) → despliegue automático a Surge → la web lo muestra al recargar (fetch sin caché).

La web **no edita el repo**: es un visor. Para añadir, cambiar o borrar una fuente se toca `constants_sources.py` y el resto fluye solo.

**🔎 Descubrimiento automático** (`fuentes_discovery`, diario): el workflow
`scripts/tools/discover_fuentes.py` propone fuentes nuevas con 4 estrategias —
IA (Gemini), blogrolls de las fuentes existentes, dominios repetidos en Hacker
News y awesome lists de GitHub —, las valida (URL viva + contenido reciente ≤30
días + score IA ≥7) y **las da de alta sola** en `FUENTES`
(`scripts/utils/constants_sources.py`), agrupadas por categoría. Deduplica
contra el archivo en disco **y** contra `public/data/fuentes.json` (donde viven
las fuentes cine que no están en `constants_sources.py`), así que no repite lo
ya registrado. El alta es lo que hace que los scrapers las usen y que
`fuentes_snapshot` actualice la web. El informe por Telegram es opcional
(`--telegram`); el historial `files/fuentes_sugeridas.json` evita repetir
candidatas.

**Estructura:**
```
public/
├── index.html              ← Visor de fuentes (una sola página)
├── css/fuentes.css         ← Design tokens dark/light + responsive
├── js/fuentes.js           ← Filtros, agrupación, orden, modal (solo lectura)
└── data/
    ├── fuentes.json        ← Snapshot generado desde FUENTES (766 fuentes)
    └── events.json         ← Eventos de la Tech Timeline (la lee scripts/scrape_october_calendar.py)
```

---

## 📡 Sources

| Categoría | Cantidad | Ejemplos |
|-----------|----------|----------|
| YouTube channels | 158 | MoureDev, Fernando Herrera, The Engineer's Digest |
| RSS feeds | 265 | TechCrunch, The Verge, Wired, Strands Agents |
| Web scraping | 344 | Anthropic, Ollama, Mistral, LangChain, Mozilla Hacks |
| GitHub Topics | 127 | AI, LLM, Docker, Kubernetes, CSS, HTML |
| GitHub Repos | 6 | OpenWiki, Meetily, AutoPR, PR-Agent, Code-to-Docs… |
| Product Hunt | 2 | AI + Developer Tools |

> Los tipos se solapan (p. ej. MoureDev tiene URL + YouTube); el total único es de **757 fuentes**.

### Clasificación por `tipo` (en `FUENTES`)

| `tipo` | Cantidad | Va a |
|--------|----------|------|
| *(sin tipo / default)* | 396 | report tech (YouTube, RSS genéricos…) |
| `noticia` | 140 | report tech (blogs AI eng, research, newsletters, ciberseguridad…) |
| `herramienta` | 219 | Report herramientas (cursos, tools, awesome, GitHub Topics…) |
| `recurso_blog` | 2 | recursos para resources.mdx del blog |

---

## 📂 Project Structure

```
scripts/
├── scrapers/                 🌐 Recolección de datos
│   ├── scraper_base.py           Extractores YouTube, Web, ScraperPro
│   ├── scrape_news.py            RSS + web + YouTube (excluye tipo=herramienta)
│   ├── scrape_tools.py           Solo tipo=herramienta → herramientas.json
│   ├── scrape_ai_tools.py        Auto-detección de herramientas IA (HF + GitHub)
│   ├── scrape_web_tools.py       Búsqueda web de tools dev → candidatos
│   ├── scrape_ai_courses.py      Cursos gratuitos de IA
│   ├── scrape_agent_skills.py    Scraping skills de agentes IA
│   ├── scrape_concepts.py        Scraping conceptos de programación
│   ├── scrape_publicapis.py      Scraping APIs públicas (con detección pricing)
│   ├── scrape_filmaffinity.py    Películas/series Filmaffinity
│   ├── scrape_filmaffinity_calendar.py  Cartelera → Google Calendar
│   ├── movie_scraper_base.py     Motor genérico SOLID para películas/series
│   ├── imdb_parental.py          Vigilancia Guía Parental IMDb
│   ├── scrape_el_nido.py         Película "El nido" (2026)
│   ├── scrape_nueve_reinas.py    Serie "Nueve reinas" (Netflix, 2027)
│   └── scrape_los_ilusos.py      Película "Los ilusos 13+13" (2026)
├── publishers/               📤 Generación y distribución
│   ├── generate_weekly.py        Recap semanal (blog)
│   ├── manage_resources.py       Gestión de resources.mdx
│   ├── merge_freefordev.py       Merge de recursos free-for-dev
│   ├── send_email.py             Newsletter Mailgun
│   ├── send_retos_email.py       Retos de programación por email
│   └── send_telegram.py          Report tech + TTS (cada 30 min)
├── tools/                    🔧 Utilidades de mantenimiento
│   ├── check_disponibilidad.py   Poda enlaces caídos (tras scrape horario)
│   ├── clean_news.py             Validación de enlaces
│   ├── fix_images.py             Pipeline de imágenes
│   ├── hunt_challenges.py        Generación de retos con IA
│   ├── make_cover_collage.py     Collages de portadas
│   ├── optimize.py               Optimización de imágenes
│   ├── translate_descriptions.py Traducción descripciones resources
│   ├── bump_updated_dates.py     updatedDate según historial
│   └── update_readme_badges.py   Badges dinámicas del README
├── utils/                    🧰 Módulos compartidos
│   ├── common.py                 Helpers de JSON, URL, dedup, AI
│   ├── constants_sources.py      FUENTES (757) + tipos
│   ├── constants_downloadfile.py Config, re-exports, templates
│   ├── constants_templates.py    Prompts y plantillas email/IA
│   ├── constants_retos.py        Templates de retos
│   ├── disponibilidad.py         Lógica de poda de enlaces
│   ├── fechas.py                 Parseo RFC822/ISO/español
│   ├── telegram_client.py        Cliente Telegram unificado
│   ├── lang_es.py                Detección de idioma
│   ├── cache.py                  Cache pluggable
│   └── ai_categories.json        166 categorías de herramientas IA
├── solutions/                💡 Base de datos de soluciones
│   ├── solutions_db.py            Lookup + generación
│   └── solutions_data.py          107 soluciones curadas
├── scrape_formulatv_telegram.py  📡 Report img: estrenos del día → Telegram (cada 15 min)
├── scrape_formulatv_espana.py    🎬 Estrenos FormulaTV España → calendario
├── scrape_tvmaze_espana.py       📺 Estrenos TVMaze ES, episodio 1 (SxE1) --year --month
├── scrape_tvmaze_espana_future.py📺 Próximos estrenos TVMaze ES
├── scrape_tmdb_espana_octubre.py 🎬 Estrenos TMDb España --year --month
├── scrape_october_calendar.py    📅 Lee events.json del gestor de fuentes
├── scrape_*_octubre*.py          🕰️ Scrapers históricos de octubre (legacy)
├── tips_generator.py             💡 Tips diarios → report tips (no lee FUENTES)
└── ai_tools_generator.py         🛠️ Herramientas IA → Report herramientas
project_generator/           🧩 Generador de proyectos → Telegram (Gemini)
tests/                        ✅ Suite pytest (306 tests)
public/                       🌐 Gestor de fuentes (visor de solo lectura)
├── index.html                ← Visor: sidebar de filtros + grupos por proyecto + modal
├── css/fuentes.css           ← Design tokens dark/light + responsive
├── js/fuentes.js             ← Filtros, agrupación, orden, modal (sin edición)
└── data/
    ├── fuentes.json          ← Snapshot generado desde FUENTES (766 fuentes)
    └── events.json           ← Eventos timeline (los usa scrape_october_calendar.py)
```

---

## ⚡ Commands

### 🌐 Scraping

| Comando | Descripción |
|---------|-------------|
| `python -m scripts.scrapers.scrape_news --tier full` | Scraping completo (RSS + web + YouTube; excluye `tipo=herramienta`) |
| `python -m scripts.scrapers.scrape_news --tier light` | Scraping ligero (solo quick sources) |
| `python -m scripts.scrapers.scrape_news --tier standard` | Solo fuentes con `url` |
| `python -m scripts.scrapers.scrape_tools` | Solo `tipo=herramienta` → `herramientas.json` |
| `python -m scripts.scrapers.scrape_ai_tools` | Auto-detección de herramientas IA |
| `python -m scripts.scrapers.scrape_web_tools --limit 15` | Búsqueda web tools dev → candidatos |
| `python -m scripts.scrapers.scrape_ai_courses` | Cursos gratuitos de IA |
| `python -m scripts.tools.check_disponibilidad` | Poda enlaces caídos del histórico |
| `python scripts/scrapers/scrape_el_nido.py --dry-run` | Scraper película "El nido" (2026) |
| `python scripts/scrapers/scrape_nueve_reinas.py --dry-run` | Scraper serie "Nueve reinas" (Netflix) |
| `python scripts/scrapers/scrape_los_ilusos.py --dry-run` | Scraper película "Los ilusos 13+13" (2026) |

### 📡 Report img (estrenos)

| Comando | Descripción |
|---------|-------------|
| `python scripts/scrape_formulatv_telegram.py --dry-run` | Estrenos del día → topic «report img» |
| `python scripts/scrape_tvmaze_espana.py --year 2026 --month 11 --dry-run` | Estrenos TVMaze ES (SxE1) |
| `python scripts/scrape_tmdb_espana_octubre.py --year 2026 --month 11 --dry-run` | Estrenos TMDb España |

### 📤 Publicación

| Comando | Descripción |
|---------|-------------|
| `python -m scripts.publishers.generate_weekly --blog-path blog` | Generar recap semanal (blog) |
| `python -m scripts.publishers.send_email` | Enviar newsletter Mailgun |
| `python -m scripts.publishers.send_email --dry-run` | Previsualizar email sin enviar |
| `python -m scripts.publishers.send_retos_email --max-retos 3` | Enviar retos de programación por email |
| `python -m scripts.publishers.send_telegram` | Enviar notificación Telegram (resumen Ollama por noticia) con TTS |
| `python -m scripts.publishers.send_telegram --dry-run` | Previsualizar Telegram sin enviar |
| `python -m scripts.publishers.send_telegram --check-pending` | Informa `pending=N` (preflight de Actions, sin enviar) |

### 💡 Tips de IT

| Comando | Descripción |
|---------|-------------|
| `python -m scripts.tips_generator` | Envía 10 tips por Telegram |
| `python -m scripts.tips_generator --dry-run` | Previsualiza los tips sin enviar |
| `python -m scripts.tips_generator --list-categories` | Lista las categorías de tips |

### 🛠️ AI Tools

| Comando | Descripción |
|---------|-------------|
| `python -m scripts.ai_tools_generator` | Envía herramienta IA por Telegram |
| `python -m scripts.ai_tools_generator --dry-run` | Previsualiza sin enviar |
| `python -m scripts.ai_tools_generator --stats` | Pool, enviados y categorías |
| `python -m scripts.ai_tools_generator --list-categories` | Lista las 166 categorías |

### ✅ Testing

| Comando | Descripción |
|---------|-------------|
| `python -m pytest tests/ -v` | Ejecutar todos los tests (306 tests) |
| `python -m pytest tests/test_solutions_db.py -v` | Ejecutar un suite específico |

---

## 🤖 GitHub Actions — 17 Workflows

| Workflow | Horario | Descripción |
|----------|---------|-------------|
| `scraper_workflow` | Sáb 07:00 UTC | Recap semanal + portadas → push al blog |
| `scrape_all` | Cada hora | light + standard + AI tools + concepts + **check_disponibilidad** (poda enlaces) |
| `daily_resources` | Diario 06:00 UTC | scrape_tools + publicapis + resources.mdx |
| `daily_content` | Cada 3 horas | Tips IT + Herramientas IA (cursos + web tools) via Telegram |
| `generate-projects` | Cada 4 horas | Genera proyectos de empleo → Telegram |
| `movie_scrapers` | Cada 3 h (:15) | El nido + Nueve reinas + Los ilusos |
| `filmaffinity_calendar` | Lun 06:00 UTC | Cartelera Filmaffinity → Google Calendar + Telegram |
| `send_email` | Diario 09:00 UTC | Newsletter Mailgun |
| `send_telegram` | Cada 30 min + 19:00 UTC | **report tech** (resumen Ollama si hay pendientes) + TTS (audio diario) |
| `formulatv_telegram` | Cada 15 min (:05/:20/:35/:50) | Estrenos/series → topic «report img» |
| `send_retos_email` | Mié/Sáb 10:00 | Retos de programación por email |
| `clean_news` | 1 Ene/Abr/Jul/Oct | Validación de enlaces |
| `hunt_challenges` | Manual (cron deshabilitado) | Generación de retos con IA |
| `optimize_images` | Manual (dispatch desde blog) | Optimización de imágenes |
| `dashboard_update` | Push (`public/**`) | Deploy del gestor de fuentes a Surge |
| `fuentes_snapshot` | Push (`constants_sources.py`) | Regenera `fuentes.json` y despliega la web |
| `fuentes_discovery` | Diario 07:30 UTC | **Busca fuentes nuevas** (IA + blogrolls + HN + GitHub) → las añade a `constants_sources.py` |
| `tests` | Push/PR a master | pytest (306 tests) |
| `translate_descriptions` | Manual | Traducción de descripciones resources |

---

## 🧪 Test Coverage

306 tests pytest cubriendo:

| Módulo | Tests |
|--------|-------|
| Cache | FileCache, CacheManager, expiración, TTL |
| Constants | 757 fuentes, tipos, templates email, retos |
| Dual sources | YouTube + web scraping |
| Estrenos & dedup | Movistar+, RSS, backfill, rutas |
| Email templates | Placeholders, headers, sección vídeo |
| Pipeline imágenes | Portadas locales, WebP/AVIF |
| AI features | 166 categorías, DB tools, cursos IA |
| Resources | Paginación, limpieza, dedup |
| Solutions | Lookup, generación multi-lenguaje |
| Utilities | JSON, URLs, dedup, AI, traducción, fechas, disponibilidad |
| Tips | Generador, base de datos, categorías |
| Movie scrapers | El nido, Nueve reinas, Los ilusos |
| Fechas & recencia | Parseo RFC822/ISO/español + regla ≤24 h |
| Telegram mensajes | Formato report tech (HTML escape, fallback) |
| Bump updated dates | updatedDate según historial |

---

## 📅 Integración Google Calendar

Las credenciales de Google OAuth se usan en local (`.env`) y en CI (secrets `GOOGLE_CREDENTIALS` / `GOOGLE_TOKEN`, workflow `filmaffinity_calendar`):

```bash
# Google OAuth
GOOGLE_CLIENT_ID=your-client-id
GOOGLE_CLIENT_SECRET=your-client-secret
GOOGLE_CALLBACK_URL=http://localhost/api/auth/google/callback
```

### Configuración en Google Cloud Console

1. **Habilitar Google Calendar API**:
   - Ve a [Google Cloud Console](https://console.cloud.google.com/)
   - Selecciona tu proyecto → **APIs y servicios** → **Biblioteca**
   - Busca **"Google Calendar API"** → **Habilitar**

2. **Configurar OAuth Consent Screen**:
   - **APIs y servicios** → **Pantalla de consentimiento OAuth**
   - Añade scope: `https://www.googleapis.com/auth/calendar`
   - Añade usuarios de prueba si está en "Testing"

3. **Verificar Redirect URI**:
   - En **Credenciales** → tu OAuth 2.0 Client ID
   - **Authorized redirect URIs**: `http://localhost/api/auth/google/callback`
   - Para producción: añade tu dominio real

### Ejemplo de uso (Python)

```python
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build

SCOPES = ['https://www.googleapis.com/auth/calendar']

flow = Flow.from_client_config(
    {
        "web": {
            "client_id": os.getenv("GOOGLE_CLIENT_ID"),
            "client_secret": os.getenv("GOOGLE_CLIENT_SECRET"),
            "redirect_uris": [os.getenv("GOOGLE_CALLBACK_URL")],
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token"
        }
    },
    scopes=['https://www.googleapis.com/auth/calendar']
)

# 1. Generar URL de autorización
auth_url, _ = flow.authorization_url(prompt='consent', access_type='offline')

# 2. Tras callback, obtener token
flow.fetch_token(authorization_response=callback_url)

# 3. Usar Calendar API
service = build('calendar', 'v3', credentials=flow.credentials)
events = service.events().list(calendarId='primary').execute()
```

### Scopes disponibles:

| Scope | Permisos |
|-------|----------|
| `https://www.googleapis.com/auth/calendar` | Lectura/escritura completa |
| `https://www.googleapis.com/auth/calendar.readonly` | Solo lectura |
| `https://www.googleapis.com/auth/calendar.events` | Solo eventos |

⚠️ **Importante**:
- Callback URL `http://localhost/api/auth/google/callback` solo funciona en local. Para producción, añade tu dominio real en Google Cloud Console.
- **Scopes**: Usa `calendar.readonly` para solo lectura, `calendar` para lectura/escritura.
- **Refresh token**: Guárdalo para no tener que re-autenticar cada vez.

---

## 🔐 GitHub Secrets

| Secret | Descripción |
|--------|-------------|
| `TELEGRAM_BOT_TOKEN` | Token del bot de Telegram |
| `TELEGRAM_REPORT_IMG_TOPIC_ID` | Topic «report img» para estrenos (`formulatv_telegram`) |
| `TELEGRAM_REPORTS_PROYECTOS_CHANNEL_ID` | Canal de proyectos de empleo (`generate-projects`) |
| `GEMINI_API_KEY` | API key de Google AI Studio |
| `MAILGUN_API_KEY` | API key de Mailgun |
| `MAILGUN_DOMAIN` | Dominio de Mailgun |
| `EMAIL_USER` | Email de destino |
| `BLOG_TOKEN` | Token de checkout del blog |
| `SALUDO_CHAT_ID` | Chat/grupo para saludos |
| `AI_TOOLS_CHAT_ID` | Chat/grupo para herramientas IA |
| `TIPS_CHAT_ID` | Chat/grupo para tips IT |
| `SURGE_TOKEN` | Token de Surge.sh |
| `GOOGLE_CREDENTIALS` | Credenciales OAuth de Google (Filmaffinity → Calendar) |
| `GOOGLE_TOKEN` | Token OAuth guardado de Google Calendar |
| `TG_API_ID` / `TG_API_HASH` / `TG_SESSION_STRING` | Sesión Telethon de Telegram |
| `TOKEN_API_ID` | API ID de Telegram (también usado como chat de noticias) |
| `DOWNLOADER_API_TOKEN` | API token del scraper semanal (portadas) |

---

## 📧 Email Newsletter

- **Agrupada por fuente** — noticias organizadas por web
- **Traducción inteligente** — solo traduce elementos nuevos
- **Resúmenes persistidos** — guardados en JSON
- **Sección de vídeos** — YouTube con thumbnail y duración
- **Diseño responsive** — móvil y escritorio
- **Retos de programación** — email dedicado con soluciones y código

---

## 🤖 Telegram Notifications — 3 reports

| Report | Fuente de datos | Script | Cadencia |
|--------|-----------------|--------|----------|
| **report tech** | `tipo != herramienta` → `noticias_historico.json` | `send_telegram.py` | cada 30 min + TTS 19:00 UTC |
| **Report herramientas** | `tipo == herramienta` + pool/cursos/candidatos | `ai_tools_generator.py` | cada 3 h |
| **report tips** | concepts + antipatterns (no lee `FUENTES`) | `tips_generator.py` | cada 3 h |
| **report img** | estrenos FormulaTV/TVMaze/Movistar+ | `scrape_formulatv_telegram.py` | cada 15 min |

- **Solo noticias** en report tech — no envía enlaces de vídeo
- **Deduplicación** — GitHub Actions Cache (noticias) / historial commiteado (herramientas)
- **TTL** — 7 días noticias, 24 horas audio
- **Filtro de tiempo** — últimas 24 horas
- **Audio TTS** — resumen de voz diario
- **Traducción inteligente** — omite ya traducidos
- **Herramientas sin repetir** — filtro nombre/URL + red de seguridad; `ai_tools_history.json` + `files/ai_tools_pool.json` en el repo

---

## 🦙 IA Local (Ollama + Qwen 2.5)

Fallback de traducción en workflows:
- **Ollama + Qwen 2.5 1.5B** en runner de Actions
- **Modelo cacheado** (`actions/cache`)
- **Fallback de Gemini** — si falla, usa Qwen local

---

## 📚 Blog Posts

Artículos relacionados en [blog-jorbencas.vercel.app](https://blog-jorbencas.vercel.app):

| Post | Descripción |
|------|-------------|
| [Tech Pulse: Dashboard Automatizado](https://blog-jorbencas.vercel.app/proyectos/tech-pulse-dashboard) | Arquitectura completa del ecosistema |
| [Instalación de Tech Pulse](https://blog-jorbencas.vercel.app/posts/instalacion-tech-pulse) | Guía paso a paso de configuración |
| [Project Generator](https://blog-jorbencas.vercel.app/proyectos/project-generator) | Generador de proyectos con IA → Telegram (doc canónica de `project_generator/`) |
| [Devjobs Automation Suite](https://blog-jorbencas.vercel.app/proyectos/devjobs-automation-suite) | Pipeline de video, bots IA y scrapers |

---

<div align="center">

**Made with ❤️ by [Jorge (@jorbencas)](https://github.com/jorbencas)**

</div>