# Contexto — test_githubActions (Sep 2026)

## Cambios recientes

### Descubrimiento de fuentes: alta automática en FUENTES (sin Telegram) — 30/12/2026
- **Decisión del usuario**: el digest de Telegram **no** debe mandarse; las
  fuentes candidatas **se añaden solas** a `FUENTES`
  (`scripts/utils/constants_sources.py`) según su categoría, y con eso basta
  para que se usen. Sustituye al paso manual de «copia la línea y haz push».
- **Nuevo `insertar_en_constants()`** en `scripts/tools/discover_fuentes.py`:
  escribe un bloque fechado justo antes del cierre de `FUENTES`, agrupado por
  las 3 categorías (`# 📰 NOTICIAS TECH` / `# 🛠 HERRAMIENTAS/DEV` /
  `# 🎬 CINE/SERIES`). Se parsea el archivo con `ast` (no se confía en el
  `FUENTES` importado al arrancar) y el alta es el único escritor del fichero.
- **Duplicados**: además de `ya_existe()` (dominio con subdominios, `github.com`
  por ruta completa, dominios de ruido), se comprueba **el nombre de la clave**
  (evita `"Xataka"` duplicado) y **`public/data/fuentes.json`**, donde viven las
  9 fuentes cine (`"proyecto": "cine"`) que no están en `constants_sources.py`
  — sin esto, `SensaCine`/`FormulaTV` se volvían a proponer cada día. Las 4
  estrategias y `main` usan ya `fuentes_registradas()` (FUENTES + web).
- **CRLF preservado**: `constants_sources.py` usa `\r\n`; se lee/escribe con
  `newline=""` para no convertir el fichero entero a LF (habría reescrito las
  900 líneas).
- **Telegram pasa a opcional** (`--telegram`). Por defecto solo imprime el
  informe en el log del workflow: `✅ Añadidas a …: N` + `↷ Omitidas: M
  (motivo×n)`, y cada candidata sale como `✔ Añadida:` o `↷ Omitida (motivo):`
  en lugar de `Pegar:`.
- **Workflow `fuentes_discovery.yml`**: commitea también
  `scripts/utils/constants_sources.py` y **sin `[skip ci]`** a propósito —
  tocar ese fichero dispara `fuentes_snapshot.yml` → regenera `fuentes.json`
  → deploy a Surge, así la web y los scrapers se enteran solos. El historial
  `files/fuentes_sugeridas.json` sigue commiteándose igual.
- **No se guarda el historial si el fallo fue de fichero** (`no se pudo
  parsear FUENTES`): así el próximo run reintenta en vez de dar las candidatas
  por vistas.
- **Tests** `tests/test_discover_fuentes.py` (33 en verde; **367 en verde**
  con `pytest tests/`): parseo del archivo, alta + dedup (URL, nombre y fuente
  solo-web), dry-run que no escribe, preservación de CRLF, archivo roto que no
  se toca e informe con `anadidas`/`omitidas`.

### Descubrimiento automático de fuentes → digest diario en Telegram — 29/12/2026
> **Obsoleto desde 30/12/2026**: la entrega por Telegram se sustituyó por el
> alta automática en `FUENTES` (ver entrada de arriba). Se mantiene como
> historia de la decisión original.
- **Nuevo `scripts/tools/discover_fuentes.py`** (+ `fuentes_discovery.yml`,
  diario 07:30 UTC + dispatch): busca fuentes nuevas **sin intervención** y
  manda un digest con la línea lista para pegar en `constants_sources.py`
  (decisión del usuario: las 3 categorías —noticias, herramientas, cine—,
  entrega por **Telegram**, frecuencia **diaria**).
- **4 estrategias**: IA (Gemini, con `AI_MODELS` en fallback y prompt con los
  dominios actuales), blogrolls (enlaces salientes de ~12 fuentes existentes),
  HN Algolia (dominios con ≥2 menciones en 30 días, API gratis) y GitHub
  `topic:awesome-list` (patrón de `scrape_ai_tools`).
- **Validación estricta** (nada entra sin pasarla): dominio/URL no está en
  `FUENTES` (github.com se compara por ruta completa; el resto por dominio con
  subdominios) ni en el historial; `verificar_url`; feed descubierto
  (`rel=alternate` + `/feed`, `/rss`, `/index.xml`…) con **≥2 items ≤30 días**
  (parse con `xml.etree` stdlib, sin dependencias nuevas) o ≥5 enlaces de
  artículos en la página; score IA ≥7; top 2 por categoría (máx 6/digest).
- **Historial** `files/fuentes_sugeridas.json` (commit automático en el
  workflow, patrón `clean_news`): evita repetir candidatas, se purga a 180
  días; si luego la añades a FUENTES, el chequeo de dominio la excluye solo.
- **Digest**: texto plano (URLs con `_` rompen Markdown), secciones por
  categoría con ⭐score, origen, RSS, validación, «por qué» y la línea
  `"Nombre": {…},` lista para copiar. Sin `GEMINI_KEY` se omite la estrategia
  IA y el score queda neutral (7) marcado «sin evaluar IA»; los fallos de una
  estrategia no tumban el run.
- **Tests** `tests/test_discover_fuentes.py` (+25, **359 en verde**): normalización/
  novedad (github por ruta, subdominios, dominios de ruido), feeds RSS/Atom,
  contenido reciente con `_get` mockeado, historial/prune, snippet (comillas,
  cine→`proyecto`, noticias→`tipo`), mensaje, `_extraer_json` y filtro por score.
- **Smoke real** `--dry-run`: 18 candidatas → 7 validadas → 4 en el digest
  (Compradiccion y Xatakaciencia vías blogroll de Xataka; 2 awesome lists de
  GitHub), 11 descartes con motivo. Docs: README (tabla + sección) y AGENTS.md.

### Gestor de fuentes: visor read-only con auto-sync + rediseño completo — 29/12/2026
- **Decisión del usuario**: la web **ya no edita** el repo (el alta/baja desde el
  navegador podía introducir errores con varias personas tocando cosas) y, si se
  hace un cambio, **que se actualice solo**. La web pasa a ser un **visor de
  solo lectura**.
- **Auto-sync** — nuevo `scripts/tools/gen_fuentes_json.py`
  (`python -m scripts.tools.gen_fuentes_json`): regenera
  `public/data/fuentes.json` desde `FUENTES` (`constants_sources.py`)
  **conservando** las 9 entradas que solo viven en la web (fuentes cine con
  `"proyecto": "cine"`: FormulaTV, SensaCine, TVMaze, Fotogramas, À Punt,
  Movistar+…). Verificado: contenido idéntico al snapshot actual (no-op).
- **Nuevo workflow `.github/workflows/fuentes_snapshot.yml`**: push a `master`
  que toque `scripts/utils/constants_sources.py` → regenera el snapshot →
  commit/push → `gh workflow run dashboard_update.yml` para desplegar a Surge
  (necesario porque el push con `GITHUB_TOKEN` no dispara otros workflows;
  `workflow_dispatch` sí está exento). `permissions: contents+actions: write`.
- **Rediseño de la web** (`public/index.html`, `css/fuentes.css`, `js/fuentes.js`
  reescritos):
  - **Layout dashboard**: header sticky con stats en vivo + **sidebar** de
    filtros (buscador con debounce, orden A→Z/Z→A/tipo/enlace, chips de
    proyecto y tipo con conteos, «solo con RSS», «solo quick», estado de
    sync + ↻ recargar).
  - **Agrupación por proyecto**: secciones colapsables (📰 Noticias tech →
    🛠 Herramientas/dev → 🎬 Películas/series → 📚 Otros) con conteo y % del
    total; el plegado se persiste en `localStorage` (`fuentes_ui_v1`, solo
    interfaz: tema, grupos, vista).
  - **Vistas tabla ⇄ tarjetas** y **modal de detalle** (`<dialog>`) con todos
    los campos de la fuente + abrir/copiar enlace.
  - Se elimina el formulario de alta, los botones Exportar/Restaurar y la
    clave vieja `fuentes_web_v1` (se borra al cargar). Responsive: en móvil
    el sidebar es un panel deslizante con backdrop.
- **Docs**: README (sección «Gestor de Fuentes» + tabla de workflows +
  estructura) y AGENTS.md (bullet de la web + fila `fuentes_snapshot`).
- **Verificación**: generador no-op, `node`-check vía `esprima` (sintaxis JS
  válida), servido con `http.server` (HTML/CSS/JS/JSON → 200), IDs JS↔HTML
  cruzados, pytest 334 en verde.

### Título = título del artículo (no la entradilla) al enviar a Telegram — 29/12/2026
- **Problema**: a Telegram llegaban «títulos» de 110–362 chars que eran la
  entradilla/parrafo de la página. Verificado en vivo: Perplexity Blog guardaba
  `Noticias·28 dic 2026Perplexity Academy: …Free two- to four-minute courses…`
  (texto de la tarjeta entera) y Tom's Hardware 253 chars (título + subtítulo del
  RSS). **60 de las 314 noticias de las últimas 24 h** tenían título >110.
- **Regla** (`TITULO_LARGO = 110`, `TITULO_MAX = 150` en `constants_downloadfile.py`):
  ≤110 → intacto; >110 → se sustituye por el **título real de la página**
  (h1 en `article`/`main` → `og:title` → `<title>` sin sufijo « | Web»; válido
  si tiene 15–300 chars); tope duro **150** cortado en palabra + `…`.
- **Nuevo `utils/common.extraer_articulo(url)`**: **un solo GET** devuelve
  `{"titulo", "texto"}` → sirve a la vez para verificar el título y como cuerpo
  del resumen Ollama (antes eran dos peticiones). `extraer_texto_articulo()` es
  ahora un wrapper (send_email intacto). Nuevos `cortar_titulo()` y
  `ajustar_titulo(guardado, pagina) → (título, ¿procede_de_la_página?)`.
- **`send_telegram`** (bucle): fetch solo si `len(título) > 110` o falta resumen
  → `ajustar_titulo` → si procede de la página se pone `traducido = False`
  (el real suele estar en inglés) → traducir → recorte a 150 → resumen Ollama
  con el texto ya descargado → mensaje. **El título corregido y la traducción
  se persisten** en `noticias_historico.json` (email/recap también se benefician).
  Verificado en vivo con la URL de Tom's Hardware: 253 → 149 chars con el
  título real.
- **Causa raíz en el scraper** (`WebExtractor.extraer_noticias`): si el `<a>`
  envuelve la tarjeta, se prefiere el **heading interno** (`h1`–`h4`) como
  título; el `href` se resuelve también desde el ancestro/descendiente `<a>`
  (selectores «heading dentro de enlace»); `get_text(" ", …)` evita palabras
  pegadas; >150 → corte + `⚠️ Título largo`. (El selector de `Perplexity Blog`
  se deja igual: no se puede verificar su HTML desde local — Cloudflare — y la
  corrección genérica cubre ambos casos de estructura.)
- **Tests**: nuevo `tests/test_titulos_noticia.py` (**17**: h1/og/title,
  sufijo web, errores, cortar/ajustar, heading interno, href desde ancestro,
  recorte en scraper) + **2 de integración** del envío (corrige y persiste /
  título corto no toca la página). **334 en verde**.

### Resumen IA por noticia en Telegram con Ollama (local) — 28/12/2026
- **Objetivo**: antes de enviar cada noticia por Telegram, acceder a su web,
  extraer el texto y generar **1 resumen** con Ollama → el mensaje pasa a ser
  **título + resumen + enlace**. Solo el reporte tech de Telegram; `send_email`
  sigue con Gemini.
- **Nuevo `utils/common.resumir_noticia_ollama()`**: ping `GET /api/tags` (3 s)
  → `extraer_texto_articulo()` (fallback: título+fuente) → `POST /api/generate`
  con `PROMPT_RESUMIR_NOTICIA` (`qwen2.5:1.5b`, temp 0.2, timeout 90 s,
  respuesta truncada a 255 chars). Respeta `OLLAMA_DISABLED` / `OLLAMA_URL` /
  `OLLAMA_MODEL`; **cualquier fallo → `None`** → la noticia se envía igual,
  solo con título + enlace. Se invoca con `asyncio.to_thread` (no bloquea el loop).
- **`construir_mensaje_noticia(titulo, url, resumen=None)`**: parámetro opcional;
  sin resumen el formato es idéntico al anterior (tests existentes intactos).
  Resumen escapado con `html.escape`; variante texto plano incluye el resumen.
- **Resumen cacheado** en `n['resumen']` del histórico (se persiste con
  `save_json` al final) → no se regenera si el envío se repite.
- **Preflight `--check-pending`** en `send_telegram.py`: escribe `pending=N` en
  `$GITHUB_OUTPUT` y sale **sin efectos secundarios** (no toca la caché de
  enviados ni el histórico). Usa la nueva **`recopilar_pendientes()`**, la misma
  función que el envío real (≤24 h por `ts`/`fecha_publicacion` + caché +
  enlace vivo) → mismos criterios en ambos pasos.
- **`send_telegram_workflow.yml`**: paso `🔎 Noticias pendientes` (tras restaurar
  la caché de Telegram) → **solo si `pending != '0'`** se cachea `~/.ollama`
  (`ollama-qwen2.5-1.5b-v1`), se instala Ollama y se hace pull de
  `qwen2.5:1.5b` (mismo patrón que `scrape_all_workflow`). **Runs sin noticias →
  cero instalación de Ollama.** El paso de envío sigue corriendo siempre porque
  gestiona el audio de voz diario (no usa Ollama).
- Verificado en local: `--check-pending` → `pending=15` sin modificar archivos;
  `--dry-run` con Ollama caído → mensaje actual; con Ollama falso → mensaje con
  resumen. Tests **315 en verde** (+9: formato con resumen, resumen vacío,
  filtros de `recopilar_pendientes`, `--check-pending` sin efectos y con
  histórico vacío, `resumir_noticia_ollama` OK/trunca/caído/desactivado).

### Fuentes ciberseguridad: +2 y `tipo: noticia` en las 8 del usuario — 17/12/2026
- **Nuevas**: Una Al día (Hispasec) `unaaldia.hispasec.com/feed/`, Escudo Digital `escudodigital.com/feed/`.
- **Ya existían → `tipo: noticia`** (report tech): BleepingComputer, The Hacker News,
  ESET WeLiveSecurity, Krebs on Security, SecurityWeek, Dark Reading.
- **BleepingComputer** RSS cambiado a mirror FeedBurner (directo → 403 Cloudflare).
- **Dark Reading** duplicado eliminado (2 entradas → 1).
- Feeds verificados 200: THN, Hispasec, Escudo, WeLiveSecurity, Krebs, Dark Reading, Bleeping FB.
  SecurityWeek FB 403 desde local (puede funcionar en Actions).
- Contadores: FUENTES 755 → **757** (265 RSS); snapshot 764 → **766** (CRLF);
  noticia 132 → **140**, default 402 → 396. Tests **306** en verde.

### README actualizado a estado real — 17/12/2026
- **17 workflows** (no 18), **306 tests** (no 266), `hunt_challenges` solo manual.
- Nueva sección **Routing por `tipo` → 3 reports Telegram** (noticia/default→scrape_news→report tech; herramienta→scrape_tools→Report herramientas; tips no lee FUENTES).
- Tabla de clasificación `tipo`: 402 default / 132 noticia / 219 herramienta / 2 recurso_blog.
- Project structure ampliado: `check_disponibilidad`, `scrape_web_tools`, `scrape_ai_courses`, `scrape_filmaffinity*`, `imdb_parental`, tools de badges/fechas, `project_generator/`.
- Sección Telegram reescrita como tabla de 4 reports (tech, herramientas, tips, img).
- Comandos de scraping actualizados (tiers, check_disponibilidad, web tools, cursos).

### Batch clasificación reports (top5 + faltantes) — +72 fuentes — 17/12/2026
- Clasificación de ~100 URLs del usuario en **report tech** / **herramientas** / **tips**;
  alta de todas las que faltaban con `tipo` correcto (tips no lee `FUENTES`).
- **Top 5**: Hugging Face Learn (herramienta), Latent Space (ya estaba),
  Anthropic Engineering (noticia), OpenAI Cookbook (herramienta),
  DeepLearning Short Courses (herramienta).
- **📰 noticia (report tech)**: blogs AI eng (Eugene Yan, Chip Huyen, Hamel, Ruder,
  Raschka, Lilian Weng, Jay Alammar, O'Reilly, KDnuggets, Analytics Vidhya,
  Towards AI, One Useful Thing…), RAG (Weaviate, Qdrant, Chroma, Milvus,
  Databricks Eng, Elastic Search Labs), research (Distill, fast.ai, Stanford AI Lab,
  arXiv cs.AI, Kaggle Blog), newsletters (The Rundown, Interconnects, Ben's Bites,
  AINewsBay, TLDR AI, Letter Radar, Top AI Blogs), LangChain.com / blog.langchain.com,
  GitHub Blog AI, RunPod/vLLM/Lovable/Sourcegraph blogs, Anthropic Engineering,
  OpenAI Codex/Platform Blog, Windsurf, Replit, Lakera, Tom Mitchell, Nando, Import AI (web).
- **🧰 herramientas (report herramientas)**: cursos/plataformas (HF Learn,
  DeepLearning Learn + Short Courses, fast.ai Course, Coursera, DataCamp,
  Kaggle Learn, Google ML, Microsoft AI Training, Elements of AI, Pinecone Learn),
  tools (LM Studio Web, LM Arena, Fal, Bolt, v0), docs/frameworks (AutoGen,
  CrewAI, Semantic Kernel, Prompting Guide, Learn Prompting, OpenAI/Anthropic
  Platform/Docs, OpenAI Cookbook), awesome (Awesome Meta, LangChain, Agentic
  Engineering, AI Weekly Blogs, 500 AI Agents).
- **Omitidos**: ya existían (Latent Space, Simon Willison, DeepLearning.ai,
  ML Mastery, LlamaIndex, HF Blog, Papers With Code, Replicate, Modal, Cursor,
  Stack Overflow, MarkTechPost, The Decoder, TAAFT, Cohere, Awesome LLM…);
  The Batch sin RSS; blog.langchain.dev ya cubierto (`LangChain`/`LangChain Blog`).
- Contadores: FUENTES 683 → **755** (158 YT, 263 RSS, 344 url; 219 herramientas,
  132 noticia, 127 GitHub Topics), snapshot → **764** (9 extras solo-cine preservados).
- Tests: **306 en verde**.

### Batch noticias (front-end, tech, IA) — +20 fuentes — 17/12/2026
- **Añadidas solo las que no estaban** de la lista del usuario (62 URLs → 42 ya
  existían). Altas nuevas con RSS verificado o selector:
  - Front-end/blogs: Codrops, WebKit Blog, A List Apart, Josh Comeau,
    Una Kravets, Bram.us, Lea Verou, Overreacted, Jake Archibald (web),
    Addy Osmani, Heydon Works, JavaScript Weekly, Frontend Focus.
  - Tech general: IEEE Spectrum, MIT Technology Review (feed general;
    ya existía el de AI), The Register (headlines generales; ya existía
    Security), Google News Tech (RSS búsqueda ≤1d ES).
  - IA: Jack Clark (Import AI), Latent Space, OpenAI Research (web).
- **Mejoras**: NVIDIA Blog y DeepMind ganan `rss` + `quick` (+`tipo` para
  cumplir el test de webs quick).
- **Omitidos** (con motivo): Ars Technica/HN/OpenAI News/HF/TechCrunch/
  Verge… ya existían; javascript.info, The Batch y daily.dev sin RSS/selector
  de noticia fiables; Feedly/Inoreader/webdevs.ro son agregadores;
  Microsoft Research Blog → 403.
- Contadores: FUENTES 663 → **683** (231 RSS), snapshot → **692**.
- Tests: `test_constants_downloadfile.py` → 22 en verde.

### GitHub tools + redes abiertas (Mastodon/Lobsters) — 17/12/2026
- **Twitter/X no alta**: API de pago, x.com bloquea; Nitter offline
  (nitter.net dice «offline», xcancel 451); RSS de perfiles Bluesky vacío.
- **Alternativas sociales** (RSS, tier light): Mastodon hashtags
  `#technology` `#cybersecurity` `#artificialintelligence` `#programming`
  `#infosec` en mastodon.social + **Lobsters** (ya existía; +`tipo: noticia`).
- **GitHub herramientas (+32)**: 12 topics (coding-agent, devops, terraform,
  ollama, local-llm, agent-framework, homeassistant, grafana, wireguard,
  gitops, ansible, blender), 10 orgs (LangChain Org, vLLM, Ollama,
  Open WebUI, n8n, LobeHub, LM Studio, Langflow, Flowise, Supabase),
  2 awesome (Claude Code, Awesome-LLM), 3 releases Atom (Ollama,
  Open WebUI, n8n). **Ojo**: clave `LangChain` del blog NO se pisa
  (org va como `LangChain Org`).
- Contadores: FUENTES 631 → **663** (158 YT, 211 RSS, 294 web;
  190 herramientas, 127 GitHub Topics), snapshot → **672**.
- Tests: **306 en verde**.

### Fuentes noticias: Brechas + Go Blog — 17/12/2026
- **Brechas** (`constants_sources.py` + snapshot): web ciberseguridad/brechas
  España, sin RSS → alta como web: `url: https://brechas.es/`,
  `selector: a[href*='/brecha/']`, `tipo: noticia`, `quick: True` (tier light).
- **Go Blog**: ya existía (`rss: https://go.dev/blog/feed.atom`, `quick: True`);
  no se duplicó.
- Contadores: snapshot 638 → **639** (CRLF preservado), FUENTES 630 → **631**
  (158 YT, 203 RSS, 278 URL; tipos se solapan). README actualizado.
- Tests: `tests/test_constants_downloadfile.py` → 22 en verde.

### Documentación de project_generator consolidada en el blog — 10/12/2026
- **Problema**: la doc de `project_generator/` estaba esparcida en 7 sitios
  (README, SECRETS, README raíz, AGENTS, contexto, .env.example y un post del
  blog desactualizado que aún describía la arquitectura vieja cross-repo).
- **Post canónico nuevo** en el blog: `/proyectos/project-generator`
  (`blog/src/content/myprojects/project-generator.mdx`) — arquitectura, flujo
  paso a paso, módulos, workflows, secrets/vars, cuota Gemini compartida con
  ~11 workflows, CLI, resiliencia, 99 tests, migración desde devjobs,
  troubleshooting y ejemplo JSON. Es la fuente con la información máxima.
- **devjobs-automation-suite.mdx** (blog): sección Project Generator reescrita
  como resumen + link al post nuevo; corregida nota de arquitectura y
  referencias viejas (workflow_call, cron lunes, OPENAI/ANTHROPIC).
- **Enlaces rotos del blog**: 10 enlaces `](/myprojects/` → `](/proyectos/`
  (la colección `myprojects` se sirve en `/proyectos/`).
- **READMEs del repo**: `project_generator/README.md` y `SECRETS.md` añaden
  el link al post arriba (contenido local intacto como atajo operativo);
  README raíz gana 1 fila en la tabla Blog Posts. AGENTS.md apunta al post.
- Build del blog verificado sin errores (`npx astro build` exit 0).

### Report 🧰 Herramientas IA: nunca repetir + pool ampliado — 24/11/2026
- **Problema**: en el report de herramientas de Telegram (cada 3 h) salían
  herramientas ya enviadas. Causas: (1) la salida de Gemini no se post-filtraba
  (el prompt solo *pedía* no repetir y solo enseñaba `sent_titles[:200]`),
  (2) `select_tools_from_db`/`select_skills_from_db` **reciclaban** la lista
  entera al agotarse, (3) los recursos del blog **no se registraban** en el
  historial, (4) sin dedup intra-lote ni por URL, (5) el historial vivía en
  `actions/cache` (clave por `run_id`) → si el save fallaba/evicionaba, rollback
  = repetición masiva.
- **Filtro estricto** (`scripts/ai_tools_generator.py`): `_norm_name`
  (minúsculas/sin acentos/puntuación) y `_norm_url` (sin www/query/slash),
  `es_duplicado`/`filtrar_nuevos` (nombre **o** URL + dedup intra-lote).
  Post-filtro **obligatorio** tras Gemini, al mezclar y de red de seguridad
  final antes de enviar. `select_*` ya **no reciclan**: si queda poco, se envía
  menos (log `⚠️ Solo N herramientas nuevas disponibles`).
- **Historial ampliado**: `sent_urls`, `sent_skills` y `sent_resources`
  (retrocompatibles) + se omite el envío si no queda nada nuevo
  (`🛑 Nada nuevo que enviar`).
- **Historial durable**: `daily_content.yml` deja `actions/cache` y
  **commitea** `ai_tools_history.json` + `files/ai_tools_pool.json`
  (`[bot] update ai tools history + pool`, `if: always()`). Efecto colateral:
  `scrape_ai_tools.py` ya puede excluir enviados.
- **Pool ampliado**: nuevo `files/ai_tools_pool.json` (DB curada + fichas
  promocionadas). `promote_to_pool()` convierte hasta 10 candidatos reales/run
  (`ai_tools_candidates.json` + `herramientas_merged.json` + `publicapis_apis.json`)
  en fichas completas con categoría válida vía Gemini (validación estricta:
  cat/`body`/`restricciones`/URL http). Prompt con hasta 2000 enviados,
  candidatos 15→30 y trending 10→25 (desde `herramientas_merged.json`).
- **DB estática**: 107 → **204 tools**, 49 → **142/166 categorías cubiertas**
  (Topaz, Demucs, Suno, Ollama, LangChain ya existentes + Meshy, Opus Clip,
  SAM 2, Axolotl, vLLM, Firecrawl, Vapi, aider, Zed…).
- **Tests**: `TestNuncaRepiten` (+11) → **281 en verde**.

### Anti-duplicados en project_generator (hash normalizado + similitud) — 18/11/2026
- **Problema**: el prompt solo mandaba hashes hexadecimales, inútiles para que
  la IA evite repetir temas; el hash lo calculaba el modelo (fórmula libre) y
  el filtro era igualdad exacta → «Gestor de tareas con FastAPI» vs «Gestor
  de tareas FastAPI» pasaba.
- **Nuevo `project_generator/src/dedup.py`**:
  `normalizar_texto` (minúsculas/sin acentos), `hash_unicidad` (MD5 16 de
  título normalizado+lenguaje+desc), `tokens_titulo` (sin stopwords; dígitos
  se conservan: «Proyecto 0» ≠ «Proyecto 1»), `similitud_jaccard`,
  `titulo_mas_similar` (umbral 0.55) y `filtrar_nuevos` (hash + similitud +
  dedup intra-lote).
- **`prompts.py`**: `build_user_prompt(..., recent_projects)` lista los
  últimos **30 títulos reales** (`Título (lenguaje, tipo)`); `validate_project_json`
  **recalcula siempre** el hash en servidor e ignora el que manda la IA;
  SYSTEM_PROMPT/requisitos piden no repetir tema, no hash.
- **`generator.py`**: historial → hashes guardados + recalculados con la
  fórmula actual (los antiguos eran sin normalizar) + títulos; filtrado con
  `filtrar_nuevos` antes de construir `Proyecto`.
- **Tests**: nuevo `project_generator/tests/test_dedup.py` (15: hash estable
  con acentos, Jaccard, intra-lote, hash siempre recalculado, títulos en el
  prompt). **99 (project_generator) + 266 (repo) en verde**.

### Disponibilidad: fuentes vivas + enlaces vivos + job `check_disponibilidad` — 18/11/2026
- **Petición**: además de la fecha (≤24 h desde el envío, ya hecha), que las
  noticias **estén disponibles**: (1) la fuente responda al scrapear y (2) el
  enlace de cada noticia responda antes de enviar.
- **Nuevo módulo `scripts/utils/disponibilidad.py`**:
  `verificar_url` (HEAD con fallback GET si 405; OK = 2xx/3xx + 401/403/419/429/999
  anti-bot/paywall; muerto = 404/410/5xx/timeout/SSL/conexión) y
  `filtrar_disponibles` (ThreadPoolExecutor 8 hilos → (vivos, muertos) preservando
  orden; items sin enlace se conservan) + `log_descartes`.
- **Fuente viva al scrapear** (`scraper_base.py`): antes `HTTP != 200 → []` sin
  avisar. Ahora `_anotar_fallo` loguea `⚠️ Fuente no disponible: X (motivo)` y
  `extraer(..., fallos=None)` rellena la lista (dual YT+Web solo anota si fallan
  ambas vías). `scrape_news` resume: `⚠️ N fuentes no disponibles: …`.
- **Enlace vivo al enviar** (tras filtro ≤24 h): `send_telegram` (mensajes +
  resumen de voz), `send_email` y `scrape_formulatv_telegram` (solo secciones
  🗞️ noticias con URL; estrenos sin enlace se conservan) descartan enlaces caídos
  con log `🔗 N descartadas: enlace caído (…)`.
- **Nuevo CLI `scripts/tools/check_disponibilidad.py`**: comprueba todas las
  fuentes de noticias de `FUENTES` (aiohttp) + los enlaces ≤24 h del histórico;
  poda los caídos (`--sin-poda` para solo informe; `--solo-fuentes`/`--solo-enlaces`).
  Verificado en vivo: 15 caídos de 3221 enlaces (404 de tabby/replicate, etc.).
- **Job nuevo `check_disponibilidad` en `scrape_all_workflow.yml`** (tras
  `scrape_all`, `if: always()`): instala deps → `python -m scripts.tools.check_disponibilidad`
  → commit `[bot] check disponibilidad (poda enlaces caídos)` si hay poda.
- **Tests**: nuevo `tests/test_disponibilidad.py` (20: códigos OK/muertos,
  fallback GET, excepciones, orden, campo `url`). **266 en verde**.

### Nueva fuente RSS: Runesoft (homelab/tech) — 17/11/2026
- **Origen**: enlace de tracking `links.runesoft.net/go/1a1eb269-…` → redirige a
  `https://blog.runesoft.net/` (Ghost: «Homelabing, tecnología, servidores y mucho
  más!»); **no estaba dada de alta** en `FUENTES`.
- **`FUENTES`** (`constants_sources.py`, sección «RSS/Web: Linux, DevOps,
  Infraestructura»): `Runesoft` → `rss: https://blog.runesoft.net/rss/` con
  `quick: True` (tier light → scraping horario). Feed verificado en vivo: 15 items
  con `title` + `link` + `pubDate` (último: 13/10/2026 → con la regla ≤24 h solo
  entrarán las publicaciones frescas).
- **Snapshot `public/data/fuentes.json`**: +1 entrada (637 → 638, formato CRLF
  preservado).
- **README**: contadores 628 → **629 fuentes**, 201 → **202 feeds RSS**, snapshot
  637 → 638. Verificado: 629 total (158 YouTube, 202 RSS, 276 web, 163 herramientas).
- Tests: 246 en verde (sin cambios en la suite).

### Regla de recencia ≤24 h en TODAS las noticias + secciones por tipología — 17/11/2026
- **Problema**: llegó a Telegram una noticia de «11 Abril 2026 Actualizado 11 Abril
  2026, 20:32» — imperdonable. Se exige noticia de la fecha de envío o, como mucho,
  las últimas 24 horas, **en todos los scrapers y envíos**, no solo en el topic
  «report img».
- **Nuevo módulo `scripts/utils/fechas.py`** (regla única compartida):
  `parsear_fecha` (RFC822/RSS, ISO, español «11 abril 2026, 20:32», dd/mm/yyyy y
  relativo «hace 3 días»), `es_reciente` (≤24 h; las fechas futuras no se descartan),
  `texto_es_reciente` (True/False, o `None` si la fuente no da fecha → cada llamante
  decide) y `extraer_fecha_de_texto` (busca una fecha absoluta dentro de un título;
  los años sueltos «El nido (2026)» no cuentan). Las fechas sin hora se interpretan
  a 00:00 (Europe/Madrid), así que «ayer» queda fuera de la ventana.
- **`scrape_news`**: descarta los items con `fecha_publicacion` >24 h **antes de
  guardarlo** en `noticias_historico.json` (también «hace 3 días» de YouTube).
- **`send_telegram`** (mensajes individuales + resumen de voz) y **`send_email`**:
  filtran por fecha de **publicación** — antes solo se miraba `ts` (fecha de scrapeo),
  de modo que una noticia vieja scrapeada hoy se enviaba igual.
- **`tips_generator.load_recent_news`**: las «NOTICIAS TECH DE HOY» del prompt de
  Gemini también respetan ≤24 h.
- **`movie_scraper_base`** (El nido / Nueve reinas / Los ilusos): el filtro anterior
  solo entendía `YYYY-MM-DD` y hacía *fail-open* con los pubDates RFC822 (causa raíz
  más probable del envío antiguo). Ahora `fecha_aceptable()` usa `parsear_fecha`; si
  `fecha_pub` está vacío, se busca la fecha en el propio título («11 Abril 2026,
  20:32») y solo se acepta si es reciente; YouTube aporta `publishedTimeText`
  («hace 3 días» → fuera). Sin fecha detectable en ningún sitio → se acepta (no hay
  evidencia de antigüedad).
- **`scrape_formulatv_telegram` (topic «report img»)**: `VENTANA_NOTICIAS_DIAS = 14`
  → `VENTANA_NOTICIAS_HORAS = 24`; con hora exacta (RSS/pubDate) → últimas 24 h, sin
  hora (notas À Punt) → solo fecha de ejecución. Backfill `VENTANA_ENVIO_NOTICIAS_DIAS`
  3 → 1. Los estrenos siguen estrictos: solo hoy.
- **Mensaje con secciones separadas por tipología** (nunca se mezclan temas):
  `📅 Estrenos del día` (agrupados por cadena) + `🗞️ Noticias (últimas 24 h)`
  (agrupadas por fuente) en el mismo mensaje de report img.
- **Tests 224 → 246**: nuevo `tests/test_fechas.py` (13), formulatv +2 (ventana 24 h,
  regresión «11 Abril 2026» y secciones del mensaje), movie scrapers +7
  (`TestFiltroFecha24h`). README/AGENTS.md actualizados.

### Fuente Strands Agents Blog en el report de noticias — 10/11/2026
- **Nueva fuente RSS en `FUENTES`**: `Strands Agents Blog`
  (`https://strandsagents.com/blog/feed.xml`) en la sección «Fuentes IA especializadas»
  → entra en el pipeline de scraping y en el report de noticias (`send_telegram`).
  Verificada con el parser real (`WebExtractor.extraer_rss`): 12 items con `pubDate`
  y enlaces correctos.
- **`FUENTES_INGLES`**: +`strands` → los títulos en inglés se detectan como EN
  (`detectar_idioma`) y se traducen antes de enviarse.
- **Contadores**: FUENTES 627 → 628, snapshot 636 → 637 (regenerado preservando
  formato CRLF y las 9 entradas extra de estrenos/noticias); README: 628 fuentes
  y 201 feeds RSS.

### Más fuentes + dedup persistente en report img — 09/11/2026
- **Fix de duplicados («siempre sale Bambalina»)**: el workflow `formulatv_telegram.yml`
  solo subía `files/formulatv_sent.json` como artifact y nunca lo restauraba → cada run
  arrancaba con el set de enviados vacío y las noticias de À Punt (ventana 14 días) se
  reenviaban **cada 15 minutos**. Ahora se restaura/guarda con `actions/cache` (mismo
  patrón que `send_telegram_workflow`: `key: formulatv-sent-<run_id>` + `restore-keys`).
  Además `guardar_enviado` guarda una lista ordenada y descarta las claves más antiguas
  (antes un `set` sin orden podía descartar recién añadidas al superar 1000).
- **Fuente 6 — Movistar+**: `parse_movistar_estrenos()` lee la sección «Hoy en M+ Estrenos»
  del canal (EPG SSR de `movistarplus.es`); solo la primera colección, las recomendaciones
  («Si te gusta…», «Descubre…») se ignoran.
- **Fuente 7 — RSS de noticias de series/cine**: `parse_rss_noticias()` genérico
  (title + link + pubDate, admite Atom con fecha ISO vía `fromisoformat`) con
  `NOTICIAS_RSS` = FormulaTV (`xml/formulatv.xml`), Fotogramas (`rss/all.xml`) y
  SensaCine (`rss/noticias.xml`). Ventana de 14 días + dedup `titulo|fecha`, igual que À Punt.
- **TVMaze ampliado**: estrenos de temporada (episodio 1 de **cualquier** temporada,
  no solo S1E1) — S2E1/S3E1 también se envían.
- **Backfill silencioso** (`partir_backfill` + `VENTANA_ENVIO_NOTICIAS_DIAS = 3`):
  las noticias con más de 3 días se marcan como enviadas **sin enviar** → evita inundar
  el canal con el histórico en la primera ejecución o tras una caída larga.
- **FUENTES 572 → 627** (+55): 19 RSS dev (Julia Evans, Dan Luu, Simon Willison,
  Pragmatic Engineer, Changelog, Python Insider, Node.js, Rust, Go, Kotlin, .NET, Spring,
  Vue, Svelte, Deno, PostgreSQL, Android Developers, Netflix Tech, Stripe), 26 GitHub
  Topics (rust, python, go, typescript, react, vuejs, nextjs, tailwindcss, postgresql,
  sqlite, graphql, cli, neovim, vscode-extension, homelab, monitoring, observability, mcp,
  embeddings, vector-database, browser-extension, voice-assistant, ffmpeg, home-automation,
  raspberry-pi, self-hosted), 9 awesome lists (rust/go/react/vue/nodejs, public-apis,
  awesome-llm-apps, awesome-mcp-servers, awesome-sysadmin) y OpenAlternative (RSS tools).
- **Snapshot del gestor `public/data/fuentes.json` 576 → 636**: regenerado desde FUENTES
  + entradas de scraper (se conservan las 4 de estrenos y se añaden `Movistar+ Estrenos`,
  `FormulaTV/Fotogramas/SensaCine Noticias RSS` y `À Punt Noticias` con `proyecto: cine`).
- **README**: contadores actualizados (18 workflows, 627 fuentes, 636 en el snapshot, 223 tests).
- **Bug de rutas (causa raíz del dedup)**: `REPO_DIR = SCRIPT_DIR.parent.parent` sobraba
  un nivel en los 5 scripts de la raíz de `scripts/` → `files/formulatv_sent.json`,
  `config/google_token.json` y los JSON de estrenos se escribían **fuera del repo**
  (`dev/files/`). Corregido a `SCRIPT_DIR.parent` en `scrape_formulatv_telegram`,
  `scrape_formulatv_espana`, `scrape_tvmaze_espana(+future)` y `scrape_tmdb_espana_octubre`.
- **Pre-seed**: `files/formulatv_sent.json` commiteado con las 124 claves actuales →
  la primera ejecución tras el push no reenvía nada histórico.
- **Tests 214 → 224**: parsers Movistar+/RSS (RSS+Atom), `partir_backfill`, TVMaze S2E1
  y test de regresión de rutas (`REPO_DIR`/`SENT_FILE` dentro del repo).
- Verificado en vivo con `--dry-run`: Movistar+ 18 estrenos, RSS FormulaTV 30 /
  Fotogramas 50 / SensaCine 20, backfill de 33 noticias antiguas marcadas sin enviar.

### Enlaces correctos en Telegram + noticias de "Bambalina" (À Punt) — 05/11/2026
- **Report img** (`scrape_formulatv_telegram.py`): «Leer artículo» pasa de texto
  crudo `🔗 Leer artículo (https://…)` a **`<a href>` azul clicable** con
  `parse_mode: HTML` (ya se usaba HTML); todo lo interpolado (título, cadena,
  sinopsis, fuentes) va escapado con `html.escape` para que un `&`/`<` no rompa
  el parseo.
- **Reporte tech** (`publishers/send_telegram.py`): nueva función pura
  `construir_mensaje_noticia()` → **`💻 <b>título</b>` + `<a href="…">Abrir noticia</a>`**
  en HTML (antes Markdown legacy `[Abrir noticia](url)` que se rompía con `_`/`(`
  en la URL y el fallback mostraba `Abrir noticia(url)` en crudo). Fallback a
  texto plano si Telegram rechaza el HTML; imports de `edge-tts`/`google-genai`
  ahora son perezosos (el módulo se puede importar sin esas librerías).
- **Fuente 5 en report img — À Punt / serie «Bambalina»**: `parse_apunt_notas()`
  (notas de premsa de `apuntmedia.es/sala-de-premsa/notes-de-premsa/`, filtro por
  keyword `bambalina`, fecha `dd/mm/yyyy`) + `parse_apunt_rss()` (RSS del sitio
  con `ElementTree`, cubre artículos `/noticies/`). A diferencia de los estrenos
  (fecha estricta == hoy), las noticias usan **ventana de 14 días**
  (`filtrar_noticias()`); el dedup `titulo|fecha` garantiza un solo envío.
  Salen en su grupo `📍 À Punt` sin tag «🎬 Película» (`capitulos=None`) y el pie
  «Fuentes: …» incluye À Punt.
- Tests: +11 (formato HTML/escapado del report img, parsers À Punt, ventana de
  fechas, `construir_mensaje_noticia`) → **214 tests**.

### Gestor de fuentes: etiquetas de proyecto + div explicativo — 05/11/2026
- **Div explicativo en la web** (`section.contexto`): qué es el gestor y a qué proyecto
  alimenta cada etiqueta — 📰 Noticias tech → histórico (newsletter/Telegram/recap),
  🛠 Herramientas/dev → resources del blog, 🎬 Películas/series → topic «report img»,
  📚 Otros/recursos — con **conteos en vivo** por proyecto.
- **Etiqueta de proyecto derivada automáticamente** en `fuentes.js` (`proyectoDe()`):
  1) campo explícito `proyecto` → 2) `tipo: herramienta` → 3) `tipo: recurso_blog` →
  4) keywords de cine en nombre/URL (CINE_RE) → 5) tenga url/rss/yt → tech → 6) otros.
  **No** se toca `constants_sources.py` ni `FUENTES`.
- **UI**: chips de proyecto en segunda fila, columna **Proyecto** en la tabla con badge
  (`.proy-*`), buscador que también casa por etiqueta de proyecto («cine» → las 4 fuentes
  de estrenos), responsive ya apila la columna en móvil.
- **+4 fuentes en `public/data/fuentes.json`** (572 → 576): FormulaTV Calendario,
  SensaCine Estrenos, Filmaffinity Estrenos y TVMaze Schedule ES, con
  `subtipo: estreno` y `proyecto: cine` (solo las lee la web; el script de estrenos
  mantiene sus URLs propias).

### Estrenos del día → topic "report img": +fuentes, +frecuencia y fecha estricta — 04/11/2026
- **"Los ilusos 13+13" deja de enviarse a Telegram**: en `movie_scrapers.yml` se quitó
  `--enviar` del job `los_ilusos` (sigue scrapeando y commiteando `files/los_ilusos.json`,
  pero no manda fotos ni resúmenes). Blocklist extra `TITULOS_EXCLUIR` en el script de estrenos.
- **`scrape_formulatv_telegram.py` ampliado** a 4 fuentes de estrenos (sin tokens):
  FormulaTV (calendario series), SensaCine (`peliculas/estrenos/`),
  Filmaffinity (`main.html`, fechas sin año → año actual) y TVMaze
  (`schedule?country=ES`, solo S1E1 para no inundar). Si una fuente falla, se envían las demás.
- **Fecha de ejecución estricta (Europe/Madrid)**: solo se envían items con
  `fecha == hoy` en todos los parsers + filtro central `filtrar_estrenos()`.
  `movie_scraper_base._get_execution_date()` cambia el fallback UTC → Europe/Madrid
  (el filtro `item_date != EXECUTION_DATE → descartar` ya existía).
- **Frecuencia**: `formulatv_telegram.yml` 30 min → **cada 15 min** (`5,20,35,50`);
  `movie_scrapers.yml` 6h → **cada 3h** (`15 */3`, offset para no chocar con otros bots).
- **Fix**: `formulatv_telegram.yml` pasaba `--crear-eventos --guardar-json` (flags inexistentes
  con `|| true`) → nunca había enviado nada en CI; ahora ejecuta el script directo.
- Nuevos tests: `tests/test_formulatv_estrenos.py` (parsers, fechas, blocklist, dedup).

### Reescritura de la web: solo gestor de fuentes — 04/11/2026
- **La web pasa a ser únicamente un gestor de fuentes** de scraping (decisión del usuario:
  "borrar todo, solo fuentes" + persistencia visual sin tocar los scrapers).
- Nueva web estática en `public/`:
  - `index.html` — lista de las 572 fuentes (snapshot `data/fuentes.json`), filtros por tipo,
    alta/baja con validación, exportar JSON, restaurar snapshot, tema dark/light.
  - `css/fuentes.css` + `js/fuentes.js` — estilos y lógica; los cambios se guardan en
    `localStorage` (`fuentes_web_v1`) y **no** modifican `FUENTES` del repo.
- **Eliminado lo anterior**: `timeline.html`, `dashboard.html`, `css/`, `js/`, `mdtools/`,
  `optimizado/`, `data/news.json`, `data/github.json`, `mdtools/` (raíz),
  `scripts/utils/constants_mdtools.py` y `HTML_TEMPLATE` (en `constants_templates.py`).
  Se conserva `public/data/events.json` (lo lee `scripts/scrape_october_calendar.py`).
- **`scripts/publishers/generate_weekly.py`** (728 → 413 líneas): ya NO genera el dashboard
  HTML ni `news.json` ni precarga avatares; solo el recap del blog. Eliminado el flag
  `--dashboard-only` y la dependencia de `ScraperPro`.
- **`.github/workflows/dashboard_update.yml`**: de "regenerar + deploy" a deploy estático
  (`npx surge public …`) al hacer push que toque `public/**`.
- README.md y AGENTS.md actualizados (secciones Timeline/Dashboard borradas).

### Nuevos scrapers: "Nueve reinas" y "Los ilusos 13+13" — 16/09/2026
- Nuevo `scripts/scrapers/scrape_nueve_reinas.py`: recopila noticias sobre la serie
  **"Nueve reinas" (Netflix, 2027)**, adaptación de la película argentina de Fabián Bielinsky,
  con Álvaro Morte, Patrick Criado, Aura Garrido y José Coronado. Ambientada en el Madrid de 2012.
  - `senales_negativas` excluye la película original (2000), "Criminal" (2004), "Bluffmaster" (2005).
  - `anios_otros` excluye años anteriores a 2026.
  - Workflow: `.github/workflows/nueve_reinas_scrape.yml` (cada 6h, :23).
- Nuevo `scripts/scrapers/scrape_los_ilusos.py`: recopila noticias sobre la película
  **"Los ilusos 13+13" (2026)**, revisión/reworked de "Los ilusos" (2013) de Jonás Trueba,
  con Francesco Carril, Aura Garrido y Vito Sanz.
  - `senales_negativas` excluye la película original (2013) y otras películas de Trueba.
  - `anios_otros` excluye años anteriores a 2026.
  - Workflow: `.github/workflows/los_ilusos_scrape.yml` (cada 6h, :37).

### Refactor SOLID del motor de películas — 12/09/2026
- El scraper de "El nido" usa un motor genérico SOLID en
  `scripts/scrapers/movie_scraper_base.py`:
  - **SRP**: `MovieConfig` (solo datos), `RelevanceFilter` (relevancia),
    `MovieClassifier` (clasificación), `MovieNewsScraper` (recopilar/anexar/
    cargar/validar_ia), `TelegramNewsSender` (envío) y `ejecutar()` (orquestación).
  - **OCP**: se añade una película con una nueva `MovieConfig` (queries, señales,
    anios, titulos_clave, clasificador, `ia_prompt`, `regla_extra`) sin tocar el motor.
  - **LSP/ISP/DIP**: `MovieNewsScraper` depende de `MovieConfig`, no de globals.
- `scrape_el_nido.py` queda como **config + entry point**:
  ya NO muta globals del motor (antes sobrescribía constantes vía monkey-patching;
  ahora es data-driven).
- Nuevo `scripts/scrapers/imdb_parental.py`: la vigilancia de Guía Parental de
  IMDb se extrae a `IMDBParentalMonitor` (SRP).

### Nuevo: recopilación de la película "El nido" (2026) — 12/09/2026
- Nuevo script `scripts/scrapers/scrape_el_nido.py`: recopila y archiva toda la información
  sobre la película **"El nido" (2026)**, thriller/terror psicológico de Hugo Stuven (Filmax)
  con Michelle Jenner, estrenada en cines el **11/09/2026**.
- **Reutiliza el motor de `movie_scraper_base.py`** → `MovieNewsScraper` + `RelevanceFilter` + `TelegramNewsSender`.
  Este scraper se define como una `MovieConfig` propia con `ia_prompt` de "El nido",
  sin tocar el motor.
- **Enfoque desnudez/sexo/spoilers**: búsquedas explícitas ("El nido desnudos", "sexo",
  "desnudez", "tetas", "escenas de sexo", "guía parental", "spoilers/final explicado",
  "bañera", "baño", "bathtub", "bath scene"), se vigilan sitios de reseñas/spoilers
  (letterboxd, reddit, kids-in-mind, screenit, imdb parents guide, decine21...) y
  `SENALES_CINE`/`CLASIFICADOR` incluyen términos de contenido adulto + spoilers.
- **Búsqueda en inglés**: queries para "The Nest 2026" con nudidad, sex scenes, spoilers,
  parental guide. `senales_negativas` excluye otras películas "The Nest" (2020, Jamie Dornan).
- Anti falsos positivos "El nido": señales fuertes del reparto/productora + señales negativas
  de nidos de pájaros/naturaleza y de otras obras homónimas + años distintos de 2026.
  Validación opcional con Gemini (prompt propio).
- Salida acumulada en `files/el_nido_pelicula.json`.
- Nuevo workflow `.github/workflows/el_nido_scrape.yml`: cada 6 horas (`47 */6 * * *`) +
  `workflow_dispatch`, con `--enviar` y commit del JSON a master.

### Expanded content sources — 08/07/2026
- **RSS Feeds (32)**: web.dev, MDN Blog, CSS-Tricks, Smashing Magazine, Can I Use, hacks.mozilla.org, Chrome Developers, W3C Blog, Linux.com, Hacker News, Lobsters, InfoQ, Ars Technica, OpenAI Blog, Anthropic Blog, Google AI Blog, and more
- **HTML Scraping (82)**: Xataka, Genbeta, ComputerHoy, Slashdot, 36Kr, The Verge, TechCrunch, etc.
- **GitHub Topics (52)**: AI, LLM, AI Agents, ML, video-editing, screen-recording, content-creation, markdown, git, docker, container, kubernetes, algorithms, data-structures, generative-ai, ai-coding, open-source, awesome-lists, image-processing, document-processing, pdf, office, presentation, data-pipeline, etl, workflow-automation, documentation-generator, ai-code-review, meeting-assistant, transcription, speech-to-text, wiki, knowledge-base, ai-agent, rag, css, html, web-standards, frontend, linux-config, dotfiles, linux-admin, best-practices, coding-guidelines, style-guide, xml, yaml
- **GitHub Collections (1)**: AI tools
- **GitHub Repos (5)**: OpenWiki, Meetily, Code-to-Docs, AutoPR, PR-Agent
- **Product Hunt (1)**
- **YouTube Channels (158)**: Various tech channels
- `--quick` flag makes RSS sources available for hourly scraping (light tier)

### Expanded tool sources — 08/07/2026
- `constants_downloadfile.py`: añadidos 15 nuevos GitHub Topics para scraping de herramientas:
  - Video: `video-editing`, `screen-recording`
  - Content: `content-creation`, `markdown`
  - Git: `git`, `version-control`
  - Docker: `docker`, `container`, `kubernetes`
  - Algorithms: `algorithms`, `data-structures`, `competitive-programming`
  - AI: `generative-ai`, `ai-coding`
  - Open Source: `open-source`, `awesome-lists`
- `manage_resources.py`: `deduplicate_all_files()` ahora deduplica cross-file (global_seen_urls)
- `manage_resources.py`: `fix_malformed_cards()` corrige tags ResourceCard con `/` en vez de `/>`
- Tests: 101 tests (nuevos: TestDeduplicateAllFiles, TestFixMalformedCards)

### Dedup + traducción resources — 06/07/2026
- `manage_resources.py`: añadido `--dedup` que fusiona secciones con mismo ID y elimina tarjetas duplicadas por URL
- `manage_resources.py`: añadido `--translate` que traduce descripciones al español vía Gemini (heuristic: >=60% ASCII = inglés)
- `daily_resources.yml`: añadido `--dedup` al comando diario (previene duplicación de secciones)
- `merge_sections()`: función que agrupa secciones por ID y deduplica cards por `href`
- `deduplicate_all_files()`: fusiona todos los resources*.mdx en uno, elimina duplicados, repagina
- Formato ResourceCard/ResourceCategory: migración completa (sin HTML inline legacy)
- Tests: 96 tests (28 específicos de manage_resources)
- Commit: `[manage_resources] add --dedup (merge sections + dedup cards) and --translate (Gemini ES)`

### Traducciones y dark theme — 05/07/2026

### Traducciones y dark theme — 05/07/2026
- `FUENTES_INGLES` ampliado con `freecodecamp` y `nethermind` para traducción de títulos YT inglés
- `generate_weekly.py`: ahora ejecuta `traducir_titulos_ia` sobre todo el histórico antes de renderizar el dashboard, y guarda los títulos traducidos al JSON
- Dark theme: `.news-item .news-title` usa gradient `#60a5fa → #3b82f6` (más oscuro, del commit df4725a)

### Telegram: traducción y mensajes limpios — 04/07/2026
- `traducir_titulo()`: traduce títulos al español vía Gemini con `PROMPT_TRADUCIR_TITULOS`
- Eliminada línea de fuente/fecha del mensaje (solo queda icono + título + resumen + enlace)
- Eliminado botón inline "Dashboard" del mensaje
- Audio de voz: una vez al día con resumen de todos los titulares (antes era por cada noticia)
- `strip_emojis()`: elimina emojis del texto del audio para TTS más claro
- `--force-voice` para forzar envío de audio
- `telegram_voice_sent.json`: control diario de envío de voz
- Modelos gemini-2.5-flash y gemini-2.5-pro como fallback

### Weekly recap pipeline improvements — 04/07/2026
- `archivar_recaps_antiguos()`: mueve recaps de >2 semanas a `auto-news/archive/`
- SEO: un solo post por semana (evita duplicados)
- Agrupación de noticias por categoría antes de enviar a la IA (mejor contexto)
- Prompts mejorados:
  - `PROMPT_RECAP_SEMANAL`: secciones estructuradas, anti-hype, reglas de estilo explícitas
  - `PROMPT_RESUMIR_NOTICIA`: regla de 3 líneas (qué pasó → por qué importa → dato)
  - `PROMPT_RESUMIR_LOTE`: identidad Tech Pulse, tono cercano-profesional
- `obtener_recap_semanal_ia()` acepta params pre-calculados (resumen_cats, fuentes_top, texto_agrupado)
- Eliminado `TODO.txt` (todo completado)
- Actualizado README.md y contexto.md

### Simplified scraper_workflow.yml — 04/07/2026
- Eliminados pasos repetitivos que ya ejecutan otros workflows:
  - Optimize Images → `optimize_images.yml`
  - Scrape news → `scrape_hourly.yml` + `scrape_6h.yml`
  - Scrape tools → `daily_resources.yml`
  - Merge free-for.dev → `daily_resources.yml`
  - Gestionar recursos → `daily_resources.yml`
  - Send email → `send_email_workflow.yml`
  - Send Telegram → `send_telegram_workflow.yml`
  - Deploy dashboard → `dashboard_update.yml`
- **Workflow simplificado**: solo genera recap semanal + portadas y push al blog

### Social media removal — 04/07/2026
- Eliminadas todas las integraciones de redes sociales: Instagram, X/Twitter, Threads, TikTok, Google Trends
- Eliminadas ~70 fuentes sociales de `FUENTES` en `constants_downloadfile.py`
- Eliminados scripts: `scrape_social.py`, `scrape_trends.py`
- Eliminado workflow: `trends_workflow.yml` (Google Trends + TikTok)
- Eliminado step de social media del `scraper_workflow.yml`
- Eliminadas funciones: `render_social_card`, `_tipo_multimedia` (social types), `render_trends`, `cargar_trends`
- Eliminadas constantes: `TIPO_VAL_TREND`, `TIPO_VAL_SOCIAL`, `PLAYWRIGHT_SOURCES`
- Eliminado tab "Multimedia" del dashboard (solo queda YouTube)
- Eliminada sección "Tendencias" del HTML_TEMPLATE
- Actualizado `send_email.py`: eliminado soporte para trends
- Eliminado CSS social: `.social-placeholder`, `.tab-instagram`, `.tab-twitter`, `.tab-threads`, `.tab-tiktok`
- Actualizado `AGENTS.md` y `contexto.md` para reflejar cambios

### Dashboard (public/) — 01/07/2026
- Unificados filtros RSS: eliminado "RSS" de FILTRO_BADGE (quedan solo Todas/Tech)
- RSS se maneja exclusivamente como tipo de fuente (FILTRO_TIPO_FUENTE) y filtro específico (news-rss-filters)
- Separados filtros en divs: `.news-section` + `.multimedia-section` (cada uno con sus propios filtros)
- Añadida fecha dinámica en header (`#header-date`)
- Eliminado `badgeNoticias` de las dependencias de `aplicarFiltrosVideos` (era redundante)
- Rendering de YouTube mejorado: se muestran items con `id_video` correctamente

### Scripts nuevos
- `manage_resources.py`: Gestión automática de resources.mdx del blog
  - Añade herramientas nuevas de `herramientas.json` a la sección "Nuevas Herramientas"
  - Paginación automática: cuando resources.mdx > 500 tarjetas, crea resources2.mdx, etc.
  - Usa depth-based HTML parser para manejar divs anidados correctamente
  - Cada archivo mantiene su propio frontmatter y secciones

### Workflows nuevos
- `.github/workflows/dashboard_update.yml`: Se ejecuta al hacer push a master si cambian archivos JS/CSS/Python del dashboard
  - Detecta si cambiaron `generate_weekly.py` o `constants_downloadfile.py` → regenera `index.html`
  - Si solo cambiaron JS/CSS → deploy directo sin regenerar
  - Deploy automático a Surge.sh
  - Push automático de cambios generados
- `.github/workflows/daily_resources.yml`: Se ejecuta cada día a las 06:00 UTC
  - Scrapea tools (GitHub Trending + Product Hunt)
  - Ejecuta manage_resources.py contra el blog
  - Crea PR directo al blog (jorbencas/blog)
- `.github/workflows/tests.yml`: Ejecuta pytest (89 tests) en push/PR a master
- `.github/workflows/scrape_hourly_workflow.yml`: Scrape ligero cada hora (RSS + fuentes rápidas)
- `.github/workflows/scrape_6h_workflow.yml`: Scrape estándar cada 6 horas
- `.github/workflows/hunt_challenges.yml`: Genera retos con IA (domingos)
- `.github/workflows/optimize_images.yml`: Optimización de imágenes (dispatch desde blog)
  
### Fix fix_images.py — 03/07/2026
- Corregido bug donde `fix_images.py` eliminaba `import ResponsiveImage` de posts del blog
- **Causa**: el script borraba el import siempre y solo lo re-agregaba si encontraba `<ResponsiveImage` en el contenido
- **Solución**: nueva lógica condicional:
  - Si componente existe + import falta → agregar import después del frontmatter
  - Si componente NO existe + import existe → eliminar import
  - Si ambos existen → no hacer nada (mantener)
- Commit: `[fix] fix_images.py: preserve ResponsiveImage import when component is used`

## Notas
- El dashboard se despliega en Surge.sh con `dashboard_update.yml` (cambios en JS/CSS/Python) y `scraper_workflow.yml` (sábados)
- Fuentes expandidas: ~331 (32 RSS + 82 HTML + 52 GitHub Topics + 52 GitHub Collections/Repos + 1 PH + 158 YouTube)
- Los recursos NO aparecen en el dashboard — van directo al blog vía PR
- manage_resources.py usa el blog checkout en `./blog` (misma estructura que scraper_workflow.yml)
- Límite: 500 tarjetas por archivo resources.mdx (configurable con --max-cards)
- AGENTS.md: 11 workflows, pipeline de archive, SEO dedup documentado
- README.md: estructura completa del proyecto, pipelines detallados
- 89 tests pytest en `tests/` (constantes, scrapers, publishers, tools, soluciones)
- Scripts organizados: `scripts/scrapers/`, `scripts/publishers/`, `scripts/tools/`, `scripts/utils/`, `scripts/solutions/`
- Dashboard SSR: Python genera HTML completo, JS solo maneja interactividad (~135 líneas)
- Prompts de IA optimizados: anti-hype, reglas de estilo, identidad Tech Pulse
