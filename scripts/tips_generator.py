"""
Tip Diario de IT — Envía 10 tips cada 3 horas por Telegram.
Gemini genera tips dinámicos usando noticias y tools como fuente.
DB estática como fallback. Nunca repite tips.

Uso:
    python scripts/tips_generator.py                    # envía 10 tips
    python scripts/tips_generator.py --dry-run          # solo muestra, no envía
    python scripts/tips_generator.py --list-categories  # lista categorías
    python scripts/tips_generator.py --stats            # estadísticas
"""

import json
import os
import random
import sys
from datetime import datetime
from pathlib import Path

import requests

# ── Paths ──
SCRIPT_DIR = Path(__file__).resolve().parent
DB_PATH = SCRIPT_DIR / "utils" / "tips_database.json"
HISTORY_PATH = SCRIPT_DIR.parent / "tips_history.json"
NEWS_PATH = SCRIPT_DIR.parent / "files" / "noticias_historico.json"
TOOLS_PATH = SCRIPT_DIR.parent / "files" / "herramientas.json"
CONCEPTS_PATH = SCRIPT_DIR / "utils" / "concepts_database.json"
AI_TOOLS_POOL_PATH = SCRIPT_DIR.parent / "files" / "ai_tools_pool.json"
ANTIPATTERNS_PATH = SCRIPT_DIR / "utils" / "antipatterns_database.json"

sys.path.insert(0, str(SCRIPT_DIR))
from utils.telegram_client import TelegramClient
from utils.fechas import texto_es_reciente

# ── Telegram config ──
BOT_TOKEN = os.environ.get("TIPS_BOT_TOKEN", "")
CHAT_ID = os.environ.get("TIPS_CHAT_ID", "")
_client = TelegramClient(bot_token=BOT_TOKEN, chat_id=CHAT_ID)

# ── Gemini config ──
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")

# ── Todas las categorías (130+) ──
CAT_EMOJI = {
    "linux": "🐧",
    "windows": "🪟",
    "ubuntu": "🟠",
    "macos": "🍎",
    "android": "📱",
    "android_studio": "🤖",
    "ios": "🍎",
    "redes": "🌐",
    "seguridad": "🔒",
    "devops": "⚙️",
    "git": "🔀",
    "docker": "🐳",
    "kubernetes": "☸️",
    "databases": "🗄️",
    "ai": "🤖",
    "llms": "🧠",
    "ai_agents": "🦾",
    "prompt_engineering": "💬",
    "machine_learning": "📊",
    "programming": "💻",
    "python": "🐍",
    "javascript": "📜",
    "typescript": "🟦",
    "rust": "🦀",
    "go": "🐹",
    "java": "☕",
    "kotlin": "🟣",
    "cpp": "⚡",
    "c": "🔧",
    "csharp": "🎮",
    "swift": "🦅",
    "php": "🐘",
    "ruby": "💎",
    "sql": "🔍",
    "html_css": "🎨",
    "react": "⚛️",
    "vue": "💚",
    "angular": "🔴",
    "svelte": "🟠",
    "astro": "🚀",
    "nextjs": "▲",
    "nuxt": "💚",
    "nodejs": "🟢",
    "fastapi": "⚡",
    "django": "🎸",
    "flask": "🧪",
    "express": "🚂",
    "spring": "🌱",
    "dotnet": "🟣",
    "oop": "🏗️",
    "design_patterns": "🧩",
    "antipatrones": "⚠️",
    "rust_patterns": "🦀",
    "csharp_patterns": "🎮",
    "go_patterns": "🐹",
    "python_patterns": "🐍",
    "javascript_patterns": "📜",
    "typescript_patterns": "🟦",
    "arch_hexagonal": "⬡",
    "arch_clean": "✨",
    "arch_mvc": "📐",
    "arch_cqrs": "📋",
    "arch_event_sourcing": "📡",
    "solid": "💪",
    "func_prog": "λ",
    "reactive_prog": "🔄",
    "concurrent_prog": "⚡",
    "async_prog": "⏳",
    "clean_code": "✨",
    "testing": "🧪",
    "testing_python": "🐍",
    "testing_javascript": "📜",
    "testing_rust": "🦀",
    "testing_go": "🐹",
    "testing_csharp": "🎮",
    "testing_java": "☕",
    "api_design": "🔌",
    "microservices": "🔗",
    "graphql": "📡",
    "bash": "⌨️",
    "bash_scripting": "📜",
    "python_auto": "🐍",
    "cloud": "☁️",
    "aws": "☁️",
    "azure": "☁️",
    "gcp": "☁️",
    "serverless": "⚡",
    "terraform": "🏗️",
    "ansible": "🔧",
    "ci_cd": "🔄",
    "cybersecurity": "🛡️",
    "devsecops": "🔒",
    "hardware": "🔧",
    "gadgets": "📲",
    "virtualizacion": "📦",
    "open_source": "💖",
    "sdd": "📦",
    "soft_skills": "🗣️",
    "flutter": "🐦",
    "react_native": "📱",
    "scraping": "🕷️",
    "diseno_web": "🎨",
    "terminal": "💻",
    "vim": "📝",
    "vscode": "💙",
    "admin_sistemas": "🖥️",
    "linux_admin": "🐧",
    "nginx": "🌐",
    "observability": "👁️",
    "monitoring": "📊",
    "iot": "📡",
    "game_dev": "🎮",
    "unity": "🎯",
    "data_engineering": "📈",
    "big_data": "🗃️",
    "blockchain": "⛓️",
    "documentation": "📖",
    "api_docs": "📘",
    "readme": "📄",
    "swagger": "📋",
    "technical_writing": "✍️",
    "deployment": "🚀",
    "docker_deploy": "🐳",
    "k8s_deploy": "☸️",
    "vercel": "▲",
    "netlify": "🟢",
    "aws_deploy": "☁️",
    "nginx_deploy": "🌐",
    "ssl_tls": "🔒",
    "domain_dns": "🌍",
    "hosting": "🏠",
    "cdn": "🌐",
    "logging": "📝",
    "backup": "💾",
    "scaling": "📈",
    "load_balancing": "⚖️",
    "reverse_proxy": "🔄",
    "pm2": "🟢",
    "systemd": "⚙️",
    "cron_jobs": "⏰",
    "env_config": "🔐",
    "monitoring_tools": "📊",
    "prometheus": "🔥",
    "grafana": "📊",
    "datadog": "🐕",
    "new_relic": "🟢",
    "sentry": "🔴",
    "uptime_kuma": "📡",
    "log_analysis": "📝",
    "alerts": "🔔",
    "apm": "📈",
    "backend": "⚙️",
    "frontend": "🎨",
    "api_rest": "🔌",
    "api_graphql": "📡",
    "grpc": "⚡",
    "websockets": "🔗",
    "message_queue": "📮",
    "rabbitmq": "🐰",
    "kafka": "📨",
    "redis": "🔴",
    "memcached": "⚡",
    "cron_tasks": "⏰",
    "webhooks": "🪝",
    "oauth2": "🔐",
    "jwt": "🎫",
    "rate_limiting": "🚦",
    "concurrency": "⚡",
    "parallelism": "🔀",
    "goroutines": "🐹",
    "asyncio": "⏳",
    "threading": "🧵",
    "multiprocessing": "💻",
    "locks": "🔒",
    "semaphores": "🚦",
    "channels": "📡",
    "event_loop": "🔄",
    "project_management": "📋",
    "trello": "📋",
    "jira": "📋",
    "notion": "📝",
    "linear": "📐",
    "asana": "✅",
    "todoist": "☑️",
    "obsidian": "💎",
    "n8n": "⚡",
    "n8n_workflows": "🔄",
    "make": "🔧",
    "zapier": "⚡",
    "power_automate": "⚙️",
    "windows_server": "🪟",
    "active_directory": "🏢",
    "user_admin": "👤",
    "rbac": "🔐",
    "group_policy": "📜",
    "dns_server": "🌐",
    "dhcp": "📡",
    "file_server": "📁",
    "samba": "🐾",
    "ldap": "🏢",
    "sql_server": "🗄️",
    "postgresql": "🐘",
    "mysql": "🐬",
    "mariadb": "🐬",
    "oracle_db": "🔴",
    "mongodb": "🍃",
    "couchdb": "🛋️",
    "cassandra": "👁️",
    "elasticsearch": "🔍",
    "influxdb": "📈",
    "timescaledb": "⏰",
    "cockroachdb": "🪳",
    "file_system": "📁",
    "ext4": "🐧",
    "ntfs": "🪟",
    "btrfs": "🌳",
    "zfs": "🐟",
    "raid": "💾",
    "lvm": "📦",
    "nfs": "🌐",
    "smb_cifs": "🔗",
    "storage": "💾",
    "backup_tools": "💾",
    "proxmox": "📦",
    "esxi": "☁️",
    "hyper_v": "🪟",
    "user_management": "👥",
    "sudo_config": "🔑",
    "pam": "🔐",
    "ssh_keys": "🔑",
    "certificates_admin": "📜",
    "folder_organization": "📁",
    "project_structure": "🏗️",
    "monorepo_setup": "📦",
    "polyrepo": "📦",
    "testing_unit": "🧪",
    "testing_integration": "🔗",
    "testing_e2e": "🌐",
    "testing_load": "📊",
    "testing_security": "🔒",
    "testing_visual": "👁️",
    "testing_performance": "⚡",
    "mocking": "🎭",
    "test_containers": "🐳",
    "fallback_deploy": "🔄",
    "rollback": "⏪",
    "deploy_blue_green": "🔵🟢",
    "deploy_canary": "🐦",
    "feature_flags": "🚩",
    "dark_launch": "🌑",
    "legend_friday": "😱",
    "legend_99bugs": "🐛",
    "legend_it_works": "🤷",
    "legend_coment": "💬",
    "legend_stackoverflow": "📋",
    "legend_10x": "⚡",
    "legend_premature_opt": "🐌",
    "legend_no_docs": "📝",
    "legend_resume_driven": "📄",
    "conferences": "🎤",
    "podcasts_tech": "🎧",
    "roadmap_dev": "🗺️",
    "salary_tech": "💰",
    "interview_prep": "🎯",
    "cv_tech": "📄",
    "freelance": "💼",
    "remote_work": "🏠",
    "habilidades": "🧩",
    "interfaces": "🔌",
    "css_moderno": "🎨",
    "patrones_lenguajes": "🧬",
}

CAT_NAMES = {
    "linux": "Linux",
    "windows": "Windows",
    "ubuntu": "Ubuntu",
    "macos": "macOS",
    "android": "Android",
    "android_studio": "Android Studio",
    "ios": "iOS/Swift",
    "redes": "Redes",
    "seguridad": "Seguridad",
    "devops": "DevOps",
    "git": "Git",
    "docker": "Docker",
    "kubernetes": "Kubernetes",
    "databases": "Bases de datos",
    "ai": "Inteligencia Artificial",
    "llms": "LLMs/Modelos",
    "ai_agents": "AI Agents/Skills",
    "prompt_engineering": "Prompt Engineering",
    "machine_learning": "Machine Learning",
    "programming": "Programación",
    "python": "Python",
    "javascript": "JavaScript",
    "typescript": "TypeScript",
    "rust": "Rust",
    "go": "Go",
    "java": "Java",
    "kotlin": "Kotlin",
    "cpp": "C/C++",
    "c": "C",
    "csharp": "C#",
    "swift": "Swift",
    "php": "PHP",
    "ruby": "Ruby",
    "sql": "SQL",
    "html_css": "HTML/CSS",
    "react": "React",
    "vue": "Vue.js",
    "angular": "Angular",
    "svelte": "Svelte",
    "astro": "Astro",
    "nextjs": "Next.js",
    "nuxt": "Nuxt.js",
    "nodejs": "Node.js",
    "fastapi": "FastAPI",
    "django": "Django",
    "flask": "Flask",
    "express": "Express.js",
    "spring": "Spring Boot",
    "dotnet": ".NET/C#",
    "oop": "OOP/POO",
    "design_patterns": "Patrones de diseño",
    "antipatrones": "Antipatrones",
    "rust_patterns": "Patrones en Rust",
    "csharp_patterns": "Patrones en C#",
    "go_patterns": "Patrones en Go",
    "python_patterns": "Patrones en Python",
    "javascript_patterns": "Patrones en JavaScript",
    "typescript_patterns": "Patrones en TypeScript",
    "arch_hexagonal": "Arquitectura Hexagonal",
    "arch_clean": "Clean Architecture",
    "arch_mvc": "MVC/MVVM",
    "arch_cqrs": "CQRS/Event Sourcing",
    "arch_event_sourcing": "Event Sourcing",
    "solid": "Principios SOLID",
    "func_prog": "Programación Funcional",
    "reactive_prog": "Programación Reactiva",
    "concurrent_prog": "Programación Concurrency",
    "async_prog": "Programación Asíncrona",
    "clean_code": "Clean Code",
    "testing": "Testing/TDD",
    "testing_python": "Testing en Python",
    "testing_javascript": "Testing en JavaScript",
    "testing_rust": "Testing en Rust",
    "testing_go": "Testing en Go",
    "testing_csharp": "Testing en C#",
    "testing_java": "Testing en Java",
    "api_design": "Diseño de APIs",
    "microservices": "Microservicios",
    "graphql": "GraphQL",
    "bash": "Bash/Shell",
    "bash_scripting": "Bash Scripting",
    "python_auto": "Python Automation",
    "cloud": "Cloud",
    "aws": "AWS",
    "azure": "Azure",
    "gcp": "Google Cloud",
    "serverless": "Serverless",
    "terraform": "Terraform",
    "ansible": "Ansible",
    "ci_cd": "CI/CD",
    "cybersecurity": "Ciberseguridad",
    "devsecops": "DevSecOps",
    "hardware": "Hardware",
    "gadgets": "Gadgets/Tech",
    "virtualizacion": "Virtualización",
    "open_source": "Open Source",
    "sdd": "Desarrollo/CI/CD",
    "soft_skills": "Soft Skills",
    "flutter": "Flutter/Dart",
    "react_native": "React Native",
    "scraping": "Scraping/Web Scraping",
    "diseno_web": "Diseño Web",
    "terminal": "Terminal/CLI",
    "vim": "Vim/Neovim",
    "vscode": "VS Code",
    "admin_sistemas": "Administración de Sistemas",
    "linux_admin": "Linux Admin",
    "nginx": "Nginx",
    "observability": "Observabilidad",
    "monitoring": "Monitoreo",
    "iot": "IoT/Internet of Things",
    "game_dev": "Game Development",
    "unity": "Unity",
    "data_engineering": "Data Engineering",
    "big_data": "Big Data",
    "blockchain": "Blockchain",
    "documentation": "Documentación",
    "api_docs": "Documentación de APIs",
    "readme": "README/Guias",
    "swagger": "Swagger/OpenAPI",
    "technical_writing": "Escritura Técnica",
    "deployment": "Despliegue/Deploy",
    "docker_deploy": "Deploy con Docker",
    "k8s_deploy": "Deploy con Kubernetes",
    "vercel": "Vercel",
    "netlify": "Netlify",
    "aws_deploy": "Deploy en AWS",
    "nginx_deploy": "Deploy con Nginx",
    "ssl_tls": "SSL/TLS/Certificados",
    "domain_dns": "Dominios/DNS",
    "hosting": "Hosting",
    "cdn": "CDN",
    "logging": "Logging",
    "backup": "Backup/Respaldos",
    "scaling": "Escalabilidad",
    "load_balancing": "Load Balancing",
    "reverse_proxy": "Reverse Proxy",
    "pm2": "PM2/Node Process Manager",
    "systemd": "Systemd",
    "cron_jobs": "Cron Jobs/Tasks",
    "env_config": "Variables de Entorno",
    "monitoring_tools": "Herramientas Monitoreo",
    "prometheus": "Prometheus",
    "grafana": "Grafana",
    "datadog": "Datadog",
    "new_relic": "New Relic",
    "sentry": "Sentry",
    "uptime_kuma": "Uptime Kuma",
    "log_analysis": "Análisis de Logs",
    "alerts": "Alertas",
    "apm": "APM",
    "backend": "Backend",
    "frontend": "Frontend",
    "api_rest": "API REST",
    "api_graphql": "API GraphQL",
    "grpc": "gRPC",
    "websockets": "WebSockets",
    "message_queue": "Colas de Mensajes",
    "rabbitmq": "RabbitMQ",
    "kafka": "Kafka",
    "redis": "Redis",
    "memcached": "Memcached",
    "cron_tasks": "Tareas Programadas",
    "webhooks": "Webhooks",
    "oauth2": "OAuth2",
    "jwt": "JWT",
    "rate_limiting": "Rate Limiting",
    "concurrency": "Concurrencia",
    "parallelism": "Paralelismo",
    "goroutines": "Goroutines",
    "asyncio": "Asyncio",
    "threading": "Threading",
    "multiprocessing": "Multiprocessing",
    "locks": "Locks/Mutex",
    "semaphores": "Semáforos",
    "channels": "Channels",
    "event_loop": "Event Loop",
    "project_management": "Gestión de Proyectos",
    "trello": "Trello",
    "jira": "Jira",
    "notion": "Notion",
    "linear": "Linear",
    "asana": "Asana",
    "todoist": "Todoist",
    "obsidian": "Obsidian",
    "n8n": "n8n",
    "n8n_workflows": "Workflows n8n",
    "make": "Make/Integromat",
    "zapier": "Zapier",
    "power_automate": "Power Automate",
    "windows_server": "Windows Server",
    "active_directory": "Active Directory",
    "user_admin": "Administración Usuarios",
    "rbac": "RBAC/Permisos",
    "group_policy": "Group Policy",
    "dns_server": "DNS Server",
    "dhcp": "DHCP",
    "file_server": "Servidor de Archivos",
    "samba": "Samba",
    "ldap": "LDAP",
    "sql_server": "SQL Server",
    "postgresql": "PostgreSQL",
    "mysql": "MySQL",
    "mariadb": "MariaDB",
    "oracle_db": "Oracle DB",
    "mongodb": "MongoDB",
    "couchdb": "CouchDB",
    "cassandra": "Cassandra",
    "elasticsearch": "Elasticsearch",
    "influxdb": "InfluxDB",
    "timescaledb": "TimescaleDB",
    "cockroachdb": "CockroachDB",
    "file_system": "Sistemas de Archivos",
    "ext4": "EXT4",
    "ntfs": "NTFS",
    "btrfs": "BTRFS",
    "zfs": "ZFS",
    "raid": "RAID",
    "lvm": "LVM",
    "nfs": "NFS",
    "smb_cifs": "SMB/CIFS",
    "storage": "Almacenamiento",
    "backup_tools": "Herramientas Backup",
    "proxmox": "Proxmox",
    "esxi": "ESXi",
    "hyper_v": "Hyper-V",
    "user_management": "Gestión de Usuarios",
    "sudo_config": "Configuración Sudo",
    "pam": "PAM/Auth",
    "ssh_keys": "SSH Keys",
    "certificates_admin": "Certificados",
    "folder_organization": "Organización Carpetas",
    "project_structure": "Estructura de Proyectos",
    "monorepo_setup": "Monorepo",
    "polyrepo": "Polyrepo",
    "testing_unit": "Testing Unitario",
    "testing_integration": "Testing Integración",
    "testing_e2e": "Testing E2E",
    "testing_load": "Testing Carga",
    "testing_security": "Testing Seguridad",
    "testing_visual": "Testing Visual",
    "testing_performance": "Testing Rendimiento",
    "mocking": "Mocking/Stubbing",
    "test_containers": "TestContainers",
    "fallback_deploy": "Fallback Deploy",
    "rollback": "Rollback",
    "deploy_blue_green": "Deploy Blue-Green",
    "deploy_canary": "Deploy Canary",
    "feature_flags": "Feature Flags",
    "dark_launch": "Dark Launch",
    "legend_friday": "Leyenda: Viernes no Deploy",
    "legend_99bugs": "Leyenda: 99 bugs",
    "legend_it_works": "Leyenda: Funciona no toques",
    "legend_coment": "Leyenda: El comentario",
    "legend_stackoverflow": "Leyenda: Copiar de StackOverflow",
    "legend_10x": "Leyenda: Programador 10x",
    "legend_premature_opt": "Leyenda: Optimización prematura",
    "legend_no_docs": "Leyenda: No documentar",
    "legend_resume_driven": "Leyenda: Resume-driven dev",
    "conferences": "Conferencias Tech",
    "podcasts_tech": "Podcasts Tech",
    "roadmap_dev": "Roadmaps de Dev",
    "salary_tech": "Salarios Tech",
    "interview_prep": "Preparación Entrevistas",
    "cv_tech": "CV/Currículum Tech",
    "freelance": "Freelance",
    "remote_work": "Trabajo Remoto",
    "patrones_diseno": "Patrones de Diseño",
    "poo": "POO",
    "seguridad_web": "Seguridad Web",
    "rag_ai": "RAG e IA",
    "entrevistas": "Entrevistas Técnicas",
    "arquitectura": "Arquitectura",
    "bases_datos": "Bases de Datos",
    "rendering": "Renderizado",
    "multithread": "Multithreading",
    "habilidades": "Habilidades y Skills",
    "interfaces": "Interfaces y Abstract",
    "css_moderno": "CSS Moderno",
    "patrones_lenguajes": "Patrones por Lenguaje",
}

ALL_CATEGORIES = list(CAT_EMOJI.keys())

DIFF_NAMES = {1: "Básico", 2: "Intermedio", 3: "Avanzado"}


def load_database():
    with open(DB_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def load_history():
    if HISTORY_PATH.exists():
        with open(HISTORY_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"sent_titles": [], "sent_ai_tools": [], "last_run": None, "total_runs": 0, "db_exhausted": False}


def save_history(history):
    with open(HISTORY_PATH, "w", encoding="utf-8") as f:
        json.dump(history, f, indent=2, ensure_ascii=False)


def load_recent_news(count=15):
    if not NEWS_PATH.exists():
        return []
    try:
        with open(NEWS_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, list):
            return []
        # Regla ≤24 h: solo noticias publicadas hoy o en las últimas 24 horas
        data = [x for x in data
                if texto_es_reciente(x.get("fecha_publicacion", "")) is not False]
        recent = sorted(data, key=lambda x: x.get("ts", ""), reverse=True)[:count]
        result = []
        for item in recent:
            titulo = item.get("titulo", "")
            cat = item.get("categoria", "")
            fuente = item.get("fuente", "")
            if titulo:
                result.append(f"- {titulo} [{cat}] ({fuente})")
        return result
    except Exception:
        return []


def load_recent_tools(count=10):
    if not TOOLS_PATH.exists():
        return []
    try:
        with open(TOOLS_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, list):
            return []
        recent = sorted(data, key=lambda x: x.get("ts", ""), reverse=True)[:count]
        result = []
        for item in recent:
            titulo = item.get("titulo", "")
            desc = item.get("descripcion", "")
            lang = item.get("lenguaje", "")
            stars = item.get("estrellas", "")
            if titulo:
                result.append(f"- {titulo} ({lang}, ⭐{stars}): {desc}")
        return result
    except Exception:
        return []


def select_random_categories(count=6):
    return random.sample(ALL_CATEGORIES, min(count, len(ALL_CATEGORIES)))


def load_ai_tools_pool():
    """Pool de herramientas de IA (files/ai_tools_pool.json) para trucos."""
    if not AI_TOOLS_POOL_PATH.exists():
        return []
    try:
        with open(AI_TOOLS_POOL_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, list) else []
    except Exception:
        return []


def select_ai_tools_for_tricks(pool, sent_tools, count=6):
    """Muestra de herramientas IA aún no usadas en trucos."""
    sent = {s.lower().strip() for s in (sent_tools or []) if s}
    available = [
        t for t in pool
        if t.get("tool") and t.get("tool", "").lower().strip() not in sent
    ]
    random.shuffle(available)
    picked, seen = [], set()
    for t in available:
        name = t["tool"].lower().strip()
        if name in seen:
            continue
        picked.append(t)
        seen.add(name)
        if len(picked) >= count:
            break
    return picked


def build_ai_tool_tricks_prompt(tools, sent_titles, count=3):
    lines = []
    for t in tools:
        lines.append(
            f"- {t.get('tool', '')} [{t.get('cat', '')}]: {t.get('body', '')} | "
            f"workflow={t.get('workflow', '')} | combinaciones={', '.join(t.get('combinaciones') or [])} | "
            f"restricciones={t.get('restricciones', '')} | url={t.get('url', '')}"
        )
    tools_str = "\n".join(lines) if lines else "(sin herramientas)"
    titles_str = "\n".join(sent_titles[:100]) if sent_titles else "(nunca)"
    return f"""Eres un experto en herramientas de IA. Generas TRUCOS PRÁCTICOS EN ESPAÑOL sobre herramientas de IA concretas.

=== HERRAMIENTAS DEL BATCH (usa SOLO estas) ===
{tools_str}

=== TRUCOS/TITULOS YA ENVIADOS (NUNCA REPETIR) ===
{titles_str}

=== REGLAS ===
1. Genera EXACTAMENTE {count} trucos
2. Cada truco trata UNA herramienta DIFERENTE del batch (campo "tool" exacto)
3. NUNCA repitas título ni idea de la lista de enviados
4. type SIEMPRE "ai_trick"
5. cat SIEMPRE "ai"
6. title: truco concreto y accionable (máx 12 palabras), en castellano
7. body: 2-4 frases en castellano con el paso a paso o el atajo; SIN emojis
8. difficulty: 1=básico, 2=intermedio, 3=avanzado
9. Incluye mala y buena práctica (1 frase cada una)
10. workflow: copia el workflow de la herramienta si existe, si no déjalo ""
11. url: copia la url de la herramienta
12. NO inventes herramientas fuera del batch

=== RESPUESTA ===
SOLO el JSON array, sin markdown:
[{{"cat":"ai","title":"...","body":"...","mala":"...","buena":"...","difficulty":1,"type":"ai_trick","tool":"Nombre exacto","workflow":"...","url":"..."}}]"""


def _ai_tool_trick_from_pool(item):
    """Truco determinista a partir de los campos del pool (fallback sin Gemini)."""
    tool = (item.get("tool") or "").strip()
    if not tool:
        return None
    workflow = (item.get("workflow") or "").strip()
    restr = (item.get("restricciones") or "").strip()
    comb = item.get("combinaciones") or []
    body_bits = []
    if workflow:
        body_bits.append(f"Flujo recomendado con {tool}: {workflow}.")
    if comb:
        body_bits.append(f"Combínalo con: {', '.join(str(c) for c in comb[:3])}.")
    if restr:
        body_bits.append(f"Ojo: {restr.rstrip('.')}.")
    if not body_bits:
        body_bits.append(
            f"Aprovecha {tool} en tu flujo diario de IA; revisa su documentación "
            f"para límites del plan gratuito y atajos de teclado o plantillas."
        )
    dific = item.get("dific") or item.get("difficulty") or 2
    try:
        dific = max(1, min(3, int(dific)))
    except (TypeError, ValueError):
        dific = 2
    return {
        "cat": "ai",
        "type": "ai_trick",
        "title": f"Atajo práctico con {tool}"[:80],
        "body": " ".join(body_bits),
        "mala": (restr[:90] or "Usar la herramienta sin mirar límites del plan.") if restr else "Usar la herramienta sin mirar límites del plan.",
        "buena": (f"Seguir el workflow: {workflow}" if workflow else f"Leer límites y docs de {tool} antes de producir."),
        "difficulty": dific,
        "tool": tool,
        "workflow": workflow,
        "url": item.get("url", ""),
    }


def generate_ai_tool_tricks(count=3, sent_titles=None, sent_tools=None):
    """Trucos sobre herramientas de IA del pool (Gemini o fallback local)."""
    pool = load_ai_tools_pool()
    if not pool:
        print("⚠️  Pool de herramientas IA vacío. Sin trucos de herramientas.")
        return []
    tools = select_ai_tools_for_tricks(pool, sent_tools, count=max(count, 4))
    if not tools:
        return []

    if GEMINI_API_KEY:
        try:
            from google import genai
            client = genai.Client(api_key=GEMINI_API_KEY)
            prompt = build_ai_tool_tricks_prompt(tools, sent_titles or [], count)
            response = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt,
            )
            text = (response.text or "").strip()
            if text.startswith("```"):
                text = text.split("\n", 1)[1] if "\n" in text else text[3:]
                if text.endswith("```"):
                    text = text[:-3]
                text = text.strip()
            tricks = json.loads(text)
            if isinstance(tricks, list):
                valid = []
                tool_names = {t.get("tool", "").lower() for t in tools}
                for t in tricks:
                    if not all(k in t for k in ("title", "body", "tool")):
                        continue
                    if t.get("tool", "").lower() not in tool_names:
                        continue
                    t["type"] = "ai_trick"
                    t["cat"] = t.get("cat") or "ai"
                    if "difficulty" not in t:
                        t["difficulty"] = 2
                    valid.append(t)
                if valid:
                    print(f"✅ Gemini generó {len(valid)} trucos de herramientas IA")
                    return valid[:count]
        except Exception as e:
            print(f"⚠️  Gemini trucos IA falló ({e}); usando fallback del pool")

    fallback = []
    for item in tools:
        trick = _ai_tool_trick_from_pool(item)
        if trick:
            fallback.append(trick)
        if len(fallback) >= count:
            break
    if fallback:
        print(f"✅ Fallback local: {len(fallback)} trucos de herramientas IA")
    return fallback


def load_concepts_database():
    if not CONCEPTS_PATH.exists():
        return {"meta": {}, "concepts": []}
    try:
        with open(CONCEPTS_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"meta": {}, "concepts": []}


def load_antipatterns_database():
    """Antipatrones de programación e IA (scripts/utils/antipatterns_database.json)."""
    if not ANTIPATTERNS_PATH.exists():
        return {"meta": {}, "concepts": []}
    try:
        with open(ANTIPATTERNS_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict) and isinstance(data.get("concepts"), list):
            return data
        return {"meta": {}, "concepts": []}
    except Exception:
        return {"meta": {}, "concepts": []}


def select_antipatterns(ap_db, sent_titles, count=2, kinds=None):
    """Selecciona antipatrones aún no enviados; alterna programación e IA si es posible."""
    concepts = ap_db.get("concepts") or []
    sent = {str(s).lower().strip() for s in (sent_titles or [])}
    available = [
        c for c in concepts
        if str(c.get("title", "")).lower().strip() not in sent
    ]
    if kinds:
        preferred = [c for c in available if c.get("kind") in kinds]
        if preferred:
            available = preferred
    if not available:
        # fallback: reusar si ya no queda nada (mejor repetir que no mandar sección)
        available = list(concepts)
    random.shuffle(available)
    picked: list[dict] = []
    seen_titles: set[str] = set()

    def _try_take(want_kind: str | None = None) -> bool:
        for c in available:
            if want_kind is not None and c.get("kind") != want_kind:
                continue
            t = c.get("title", "")
            if t in seen_titles:
                continue
            picked.append(c)
            seen_titles.add(t)
            return True
        return False

    # 1) al menos uno de cada kind si existe
    for want in ("programming", "ai"):
        if len(picked) >= count:
            break
        _try_take(want)
    # 2) rellenar con cualquier kind
    while len(picked) < count:
        if not _try_take(None):
            break
    for c in picked:
        c.setdefault("type", "concepto")
        c.setdefault("cat", "antipatrones")
        c["source"] = c.get("source") or "db"
    return picked[:count]


def select_concepts_from_db(concepts_db, sent_titles, categories, count=5):
    all_concepts = concepts_db.get("concepts", [])
    sent = set(sent_titles)
    available = [c for c in all_concepts if c.get("title", "").lower().strip() not in {s.lower().strip() for s in sent}]
    if categories:
        preferred = [c for c in available if c.get("cat") in categories]
    else:
        preferred = available[:]
    if len(preferred) < count:
        preferred += [c for c in available if c not in preferred]
    random.shuffle(preferred)
    return preferred[:count]


def build_concepts_gemini_prompt(categories, sent_titles):
    cats_str = ", ".join(categories) if categories else "cualquier categoría"
    titles_str = "\n".join(sent_titles[:200]) if sent_titles else "(nunca se han enviado conceptos antes)"

    return f"""Eres un profesor experto en tecnologías de la información. Generas CONCEPTOS DE PROGRAMACIÓN EN ESPAÑOL para profesionales de IT.

=== CATEGORÍAS DE ESTE BATCH ===
{cats_str}

=== CONCEPTOS YA ENVIADOS (NUNCA REPETIR) ===
{titles_str}

=== REGLAS ESTRICTAS ===
1. Genera EXACTAMENTE 5 CONCEPTOS DE PROGRAMACIÓN
2. Cada concepto = UNA categoría DIFERENTE del batch
3. NUNCA repitas título, concepto ni idea de la lista de enviados
4. Cada concepto debe tener: title, summary, explanation (3-5 párrafos), code_example, use_cases, difficulty, language, interview_relevant, interview_question, interview_answer
5. TODO en CASTELLANO (español): title, summary, explanation, interview_question, interview_answer y los comentarios del code_example. Los títulos van SIEMPRE en español.
6. NUNCA uses emojis en el body ni en el título
7. Ningún término en inglés sin su traducción: si un término técnico se usa normalmente en inglés, escríbelo en castellano y añade la forma inglesa entre paréntesis la primera vez (p. ej. "cadena de caracteres (string)", "cola de mensajes (message queue)", "equilibrador de carga (load balancer)").
8. Varía dificultad: 1=básico, 2=intermedio, 3=avanzado
9. INCLUYE siempre un code_example real y ejecutable cuando el concepto lo permita (con comentarios en español)
10. INCLUYE interview_question e interview_answer para ALMENOS 3 de los 5 conceptos
11. use_cases debe ser una lista de 2-3 casos de uso reales
12. IMPORTANTE: Genera al menos 1 concepto de patrones_diseno, 1 de kafka o multithread, 1 de entrevistas
13. La explanation debe ser DIDÁCTICA y extensa: 3-5 párrafos bien estructurados: (1) qué es, con una analogía o ejemplo cotidiano; (2) cómo funciona por dentro, paso a paso; (3) cuándo usarlo y cuándo evitarlo; (4) errores o malentendidos comunes; (5) relación con otros conceptos si aplica. NUNCA una definición de una sola frase ni un párrafo genérico.
14. El summary es una frase corta (1 línea, máx. 20 palabras) que resume la idea central.

=== FORMATO DE RESPUESTA ===
SOLO el JSON array, sin markdown, sin texto adicional:
[
  {{
    "cat": "patrones_diseno",
    "title": "Patrón Observer",
    "summary": "Define una dependencia uno-a-muchos.",
    "explanation": "Explicación detallada en 3-4 párrafos sobre el patrón, cómo funciona, ventajas y desventajas...",
    "code_example": "class Subject:\\n    def __init__(self):\\n        self._observers = []\\n    def attach(self, observer):\\n        self._observers.append(observer)\\n    def notify(self):\\n        for o in self._observers:\\n            o.update(self)",
    "use_cases": ["Sistemas de eventos", "MVC", "Reactividad"],
    "difficulty": 2,
    "language": "python",
    "interview_relevant": true,
    "interview_question": "¿Qué diferencia Observer de Pub/Sub?",
    "interview_answer": "Observer es síncrono y directo. Pub/Sub usa un broker intermedio...",
    "type": "concepto"
  }}
]"""


def generate_concepts_gemini(count, categories, sent_titles):
    if not GEMINI_API_KEY:
        print("⚠️  GEMINI_API_KEY no configurada. Solo se usarán conceptos de la DB.")
        return None

    try:
        from google import genai
        client = genai.Client(api_key=GEMINI_API_KEY)
    except ImportError:
        print("⚠️  google-genai no instalado. Solo se usarán conceptos de la DB.")
        return None
    except Exception as e:
        print(f"⚠️  Error al inicializar Gemini: {e}")
        return None

    prompt = build_concepts_gemini_prompt(categories, sent_titles)

    try:
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
        )
        text = response.text.strip()
        if text.startswith("```"):
            text = text.split("\n", 1)[1] if "\n" in text else text[3:]
            if text.endswith("```"):
                text = text[:-3]
            text = text.strip()
        concepts = json.loads(text)
        if isinstance(concepts, list) and len(concepts) > 0:
            valid = []
            for c in concepts:
                if all(k in c for k in ("cat", "title", "explanation")):
                    if c["cat"] in CAT_EMOJI:
                        c["type"] = "concepto"
                        valid.append(c)
            if valid:
                print(f"✅ Gemini generó {len(valid)} conceptos nuevos")
                return valid[:count]
        print("⚠️  Respuesta de Gemini no tiene formato válido para conceptos")
        return None
    except json.JSONDecodeError:
        print("⚠️  Gemini respondió con JSON inválido para conceptos")
        return None
    except Exception as e:
        print(f"⚠️  Error al llamar a Gemini para conceptos: {e}")
        return None


def select_tips_from_db(database, history, count=5, tip_type=None):
    all_tips = database["tips"]
    sent_titles = set(history.get("sent_titles", []))
    available = [t for t in all_tips if t["title"] not in sent_titles]
    if tip_type:
        available = [t for t in available if t.get("type") == tip_type]
    if len(available) < count:
        available = [t for t in all_tips if not tip_type or t.get("type") == tip_type]
    random.shuffle(available)
    selected = []
    used_cats = set()
    for tip in available:
        if len(selected) >= count:
            break
        if tip["cat"] not in used_cats:
            selected.append(tip)
            used_cats.add(tip["cat"])
    if len(selected) < count:
        for tip in available:
            if len(selected) >= count:
                break
            if tip not in selected:
                selected.append(tip)
    return selected[:count]


def build_gemini_prompt(categories, sent_titles, news, tools):
    cats_str = ", ".join(categories) if categories else "cualquier categoría"
    titles_str = "\n".join(sent_titles[:200]) if sent_titles else "(nunca se han enviado tips antes)"
    news_str = "\n".join(news[:15]) if news else "(no hay noticias recientes disponibles)"
    tools_str = "\n".join(tools[:10]) if tools else "(no hay herramientas trending disponibles)"

    return f"""Eres un profesor experto en tecnologías de la información. Generas tips técnicos EN ESPAÑOL para profesionales de IT.

=== CATEGORÍAS DE ESTE BATCH ===
{cats_str}

=== CONCEPTOS/TIPS YA ENVIADOS (NUNCA REPETIR) ===
{titles_str}

=== NOTICIAS TECH DE HOY (usar como inspiración, basa tips en ellas siempre que sea posible) ===
{news_str}

=== HERRAMIENTAS/REPOS TRENDING DE HOY (inspiración secundaria) ===
{tools_str}

=== REGLAS ESTRICTAS ===
1. Genera EXACTAMENTE 5 tips
2. Cada tip = UNA categoría DIFERENTE del batch
3. NUNCA repitas título, concepto ni idea de la lista de enviados
4. Cada tip debe tener UNA SOLA idea clara y concreta
5. Si el tip es sobre un comando, SQL, bash, scripting, código, framework o herramienta técnica: DEBE incluir un ejemplo de código o comando real
6. Si el tip es sobre un concepto, principio, patrón o idea general: NO pongas código, solo explicación clara
7. TODO en CASTELLANO (español): title, body, mala y buena. Sin anglicismos innecesarios
8. NUNCA uses emojis en el body ni en el título
9. Ningún término en inglés sin su traducción: si un término técnico se usa normalmente en inglés, escríbelo en castellano y añade la forma inglesa entre paréntesis la primera vez (p. ej. "arranque en frío (cold start)", "equilibrador de carga (load balancer)", "función caliente (hot function)").
10. Varía dificultad: 1=básico, 2=intermedio, 3=avanzado
11. Cuando el tip mencione una SIGLA o acrónimo, SIEMPRE expande la sigla entre paréntesis la primera vez que aparezca y añade UNA frase breve que la explique en contexto.
12. Cuando el tip describa una práctica, comando o configuración técnicos, SIEMPRE rellena los campos "mala" (cómo NO se debe hacer) y "buena" (cómo se debe hacer correctamente). Si el tip es un concepto teórico puro, deja "mala" y "buena" vacíos ("").
13. El campo "body" describe el tema de forma neutra; los campos "mala" y "buena" muestran el contraste de práctica.
14. Usa "type": "tip" para conceptos, principios, definiciones. Usa "type": "trick" para comandos, atajos, herramientas prácticos con código.
15. IMPORTANTE: El campo "body" SIEMPRE debe tener contenido. NUNCA lo dejes vacío. El body es la explicación del tip, sin ella el mensaje no tiene sentido.

=== CUÁNDO INCLUIR CÓDIGO ===
- Comandos de terminal (linux, docker, git, etc.)
- SQL queries
- Scripts bash
- Código de programación (python, javascript, rust, etc.)
- Configuraciones (nginx, docker-compose, etc.)
- APIs y endpoints

=== CUÁNDO NO INCLUIR CÓDIGO ===
- Conceptos abstractos (polimorfismo, herencia, etc.)
- Principios y buenas prácticas
- Consejos de carrera
- Leyendas de programación
- Organización y arquitectura

=== EJEMPLO CON CÓDIGO (type: trick) ===
{{
  "cat": "postgresql",
  "title": "Explicar un query SQL lento",
  "body": "En PostgreSQL: EXPLAIN ANALYZE seguido de tu query te muestra el plan de ejecución real y cuánto tarda cada paso. Esencial para optimizar.",
  "mala": "SELECT * FROM usuarios WHERE email = 'test@mail.com'; sin saber por qué va lento.",
  "buena": "EXPLAIN ANALYZE SELECT * FROM usuarios WHERE email = 'test@mail.com'; para ver el plan real y los tiempos de cada paso.",
  "difficulty": 2,
  "type": "trick"
}}

=== EJEMPLO SIN CÓDIGO (concepto: type: tip) ===
{{
  "cat": "programming",
  "title": "¿Qué es polimorfismo?",
  "body": "Objetos de diferentes clases respondiendo al mismo método. Un gato.hablar() dice 'miau', un perro.hablar() dice 'guau'. El código que usa hablar() no necesita saber qué animal es.",
  "mala": "",
  "buena": "",
  "difficulty": 2,
  "type": "tip"
}}

=== EJEMPLO CON SIGLA EXPLICADA (type: tip) ===
{{
  "cat": "redes",
  "title": "Para qué sirve una VPN",
  "body": "Una VPN (Virtual Private Network, red privada virtual) crea un túnel cifrado entre tu equipo y un servidor remoto. Sirve para ocultar tu IP, protegerte en redes Wi-Fi públicas y acceder a recursos internos de una empresa como si estuvieras en la oficina.",
  "mala": "",
  "buena": "",
  "difficulty": 1,
  "type": "tip"
}}

=== RESPUESTA ===
SOLO el JSON array, sin markdown, sin texto adicional:
[{{"cat": "...", "title": "...", "body": "...", "mala": "...", "buena": "...", "difficulty": 1, "type": "tip"}}, ...]"""


def generate_tips_gemini(count, categories, sent_titles):
    if not GEMINI_API_KEY:
        print("⚠️  GEMINI_API_KEY no configurada. Solo se usarán tips de la DB.")
        return None

    try:
        from google import genai
        client = genai.Client(api_key=GEMINI_API_KEY)
    except ImportError:
        print("⚠️  google-genai no instalado. Solo se usarán tips de la DB.")
        return None
    except Exception as e:
        print(f"⚠️  Error al inicializar Gemini: {e}")
        return None

    news = load_recent_news(15)
    tools = load_recent_tools(10)
    prompt = build_gemini_prompt(categories, sent_titles, news, tools)

    try:
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
        )
        text = response.text.strip()
        if text.startswith("```"):
            text = text.split("\n", 1)[1] if "\n" in text else text[3:]
            if text.endswith("```"):
                text = text[:-3]
            text = text.strip()
        tips = json.loads(text)
        if isinstance(tips, list) and len(tips) > 0:
            valid = []
            for t in tips:
                if all(k in t for k in ("cat", "title", "body", "difficulty")):
                    if t["cat"] in CAT_EMOJI:
                        if "type" not in t:
                            t["type"] = "tip"
                        # Ensure body is not empty
                        if not t.get("body", "").strip():
                            t["body"] = t.get("title", "")
                        valid.append(t)
            if valid:
                print(f"✅ Gemini generó {len(valid)} tips nuevos")
                return valid[:count]
        print("⚠️  Respuesta de Gemini no tiene formato válido")
        return None
    except json.JSONDecodeError:
        print("⚠️  Gemini respondió con JSON inválido")
        return None
    except Exception as e:
        print(f"⚠️  Error al llamar a Gemini: {e}")
        return None


def mix_tips(gemini_tips, db_tips, total=10):
    mixed = []
    g = gemini_tips or []
    d = db_tips or []
    random.shuffle(g)
    random.shuffle(d)
    i_g, i_d = 0, 0
    while len(mixed) < total:
        added = False
        if i_g < len(g) and len(mixed) < total:
            mixed.append(g[i_g])
            i_g += 1
            added = True
        if i_d < len(d) and len(mixed) < total:
            mixed.append(d[i_d])
            i_d += 1
            added = True
        if not added:
            break
    return mixed[:total]


def interleave_tips_tricks(tips, tricks, total=10):
    mixed = []
    i_t, i_k = 0, 0
    use_tip = True
    while len(mixed) < total:
        if use_tip and i_t < len(tips):
            mixed.append(tips[i_t])
            i_t += 1
        elif not use_tip and i_k < len(tricks):
            mixed.append(tricks[i_k])
            i_k += 1
        elif i_t < len(tips):
            mixed.append(tips[i_t])
            i_t += 1
        elif i_k < len(tricks):
            mixed.append(tricks[i_k])
            i_k += 1
        else:
            break
        use_tip = not use_tip
    return mixed[:total]


DIFFICULTY_BAR = {1: "●○○", 2: "●●○", 3: "●●●"}
TYPE_LABEL = {
    "tip": "💡 Tip",
    "trick": "⚡ Trick",
    "concepto": "📘 Concepto",
    "ai_trick": "⚡ Trick",
}


_scrape_cache = {}

def scrape_definition(term):
    """Genera una definición rápida usando Wikipedia (EN) o Gemini como fallback."""
    import re
    import time
    try:
        clean_term = re.sub(r'[?!¿]', '', term).strip()
        if clean_term in _scrape_cache:
            return _scrape_cache[clean_term]
        # Mapear términos españoles a inglés para Wikipedia
        term_map = {
            "Patrón Decorator": "Decorator pattern",
            "Patrón Factory Method": "Factory method pattern",
            "Patrón Abstract Factory": "Abstract factory pattern",
            "Patrón Singleton": "Singleton pattern",
            "Patrón Proxy": "Proxy pattern",
            "Patrón Observer": "Observer pattern",
            "Patrón Strategy": "Strategy pattern",
            "Patrón Command": "Command pattern",
            "Patrón Adapter": "Adapter pattern",
            "Patrón Facade": "Facade pattern",
            "Patrón Builder": "Builder pattern",
            "Patrón Prototype": "Prototype pattern",
            "Patrón Template Method": "Template method pattern",
            "GIL y Thread": "Global Interpreter Lock",
            "GIL": "Global Interpreter Lock",
            "Double Buffering": "Double buffer",
            "Interfaces vs Clases Abstractas": "Abstract class",
            "SLA": "Service-level agreement",
            "Circuit Breaker": "Circuit breaker pattern",
            "XSS": "Cross-site scripting",
            "JWT": "JSON Web Token",
            "CSS Grid Layout": "CSS grid",
            "System Design": "Systems design",
            "Game Loop": "Game loop",
            "BFF": "Backend for Frontend",
            "ETL": "Extract, transform, load",
            "DRY": "Don't repeat yourself",
            "YAGNI": "You aren't gonna need it",
            "KISS": "Keep it simple, stupid",
            "SOLID": "SOLID",
            "MVC": "Model–view–controller",
            "MVVM": "Model–view–viewmodel",
            "CQRS": "Command, query responsibility segregation",
            "Event Sourcing": "Event sourcing",
            "Event-Driven Architecture": "Event-driven architecture",
            "Arquitectura de Microservicios": "Microservices",
            "Microservicios": "Microservices",
            "Kafka — Consumer Groups": "Apache Kafka",
            "Big-O": "Big O notation",
            "ORM": "Object-relational mapping",
            "SLA": "Service-level agreement",
            "VPN": "Virtual private network",
            "CDN": "Content delivery network",
            "IaaS": "Cloud computing",
            "PaaS": "Cloud computing",
            "SaaS": "Software as a service",
            "HTML": "HyperText Markup Language",
            "CSS": "Cascading Style Sheets",
            "Async/await": "Async/await",
            "WebSockets": "WebSocket",
            "Load Balancing": "Load balancing",
            "Reverse Proxy": "Reverse proxy",
            "RAID": "RAID",
            "LVM": "Logical Volume Manager",
            "ZFS": "ZFS",
            "NTFS": "NTFS",
            "EXT4": "Ext4",
            "Single Page Application": "Single-page application",
            "SPA": "Single-page application",
            "PWA": "Progressive web app",
            "GraphQL": "GraphQL",
            "gRPC": "GRPC",
            "OAuth2": "OAuth",
            "Rate Limiting": "Rate limiting",
            "Concurrency": "Concurrency",
            "Parallelism": "Parallel computing",
            "Goroutines": "Goroutine",
            "Asyncio": "Asyncio",
            "Threading": "Thread (computing)",
            "Multiprocessing": "Multiprocessing",
            "Locks": "Lock (computer science)",
            "Semaphores": "Semaphore (programming)",
            "Event Loop": "Event loop",
            "Feature Flags": "Feature toggle",
            "Dark Launch": "Dark launch",
            "Blue-Green Deploy": "Blue-green deployment",
            "Canary Deploy": "Canary release",
            "Rollback": "Rollback",
            "Failback": "Failback",
            "Failover": "Failover",
            "Latencia": "Latency (engineering)",
            "Throughput": "Throughput",
            "Escalabilidad": "Scalability",
            "Resiliencia": "Resilience (engineering)",
            "Observabilidad": "Observability",
            "Telemetry": "Telemetry",
            "Logging": "Logging",
            "Profiling": "Profiling (computer programming)",
            "Benchmarking": "Benchmark (computing)",
            "A/B Testing": "A/B testing",
            "Feature Toggles": "Feature toggle",
            "Code Review": "Code review",
            "Pair Programming": "Pair programming",
            "Mob Programming": "Mob programming",
            "Clean Code": "Clean Code",
            "Refactoring": "Code refactoring",
            "Technical Debt": "Technical debt",
            "Code Smell": "Code smell",
            "Anti-pattern": "Anti-pattern",
            "Design Smells": "Code smell",
            "Docker — Contenedores": "Docker",
            "JavaScript Worker Threads": "Web Worker",
            "Replication y Sharding": "Shard (database architecture)",
            "Technical Debt — Cuándo pagar la deuda": "Technical debt",
            "Kafka — Fundamentos": "Apache Kafka",
            "Kafka vs RabbitMQ vs Redis Pub/Sub": "Message queue",
            "Circuit Breaker — Tolerancia a Fallos": "Circuit breaker pattern",
            "Access Token vs Refresh Token": "OAuth",
            "Kotlin Coroutines": "Kotlin",
            "Python multiprocessing — Paralelismo real": "Multiprocessing",
            "Patrón Singleton": "Singleton pattern",
            "Patrón Decorator": "Decorator pattern",
            "Patrón Proxy": "Proxy pattern",
            "Patrón Observer": "Observer pattern",
            "Patrón Factory Method": "Factory method pattern",
            "Patrón Abstract Factory": "Abstract factory pattern",
            "Patrón Strategy": "Strategy pattern",
            "Patrón Command": "Command pattern",
            "Patrón Adapter": "Adapter pattern",
            "Patrón Facade": "Facade pattern",
            "Patrón Builder": "Builder pattern",
            "Patrón Template Method": "Template method pattern",
            "Saga Pattern — Transacciones Distribuidas": "Saga pattern",
            "JWT — JSON Web Token": "JSON Web Token",
            "XSS — Cross-Site Scripting": "Cross-site scripting",
            "CSS :has() selector — Selector padre": "CSS",
            "Interfaces vs Clases Abstractas — Cuándo usar cada una": "Abstract class",
            "System Design — Diseño de Sistemas": "Systems design",
            "BFF (Backend for Frontend) — Patrón de arquitectura": "Backend for Frontend",
            "Game Loop — Bucle del Videojuego": "Game loop",
            "Frame Rate y V-Sync": "Frame rate",
            "Double Buffering": "Double buffer",
            "DRY — No te repitas (pero con criterio)": "Don't repeat yourself",
            "AI Agents — Agentes Autónomos": "Software agent",
            "Design Smells — Señales de código mal diseñado": "Code smell",
            "CQRS — Command Query Responsibility Segregation": "Command, query responsibility segregation",
            "Abstracción": "Abstraction (computer science)",
            "Polimorfismo": "Polymorphism (computer science)",
            "Herencia (programación)": "Inheritance (object-oriented programming)",
            "Encapsulamiento": "Encapsulation (programming)",
            "Kubernetes — Orquestación de Contenedores": "Kubernetes",
            "GraphRAG — RAG con Grafos de Conocimiento": "Knowledge graph",
            "Event-Driven Architecture": "Event-driven architecture",
            "Arquitectura de Microservicios": "Microservices",
            "Microservicios": "Microservices",
        }
        english_term = clean_term
        for esp, eng in term_map.items():
            if esp.lower() in clean_term.lower():
                english_term = eng
                break
        # Simplificar términos muy largos
        words = english_term.split()
        if len(words) > 3:
            english_term = ' '.join(words[:3])
        # Cache key
        cache_key = english_term.lower()
        if cache_key in _scrape_cache:
            return _scrape_cache[cache_key]
        url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{english_term.replace(' ', '_')}"
        resp = requests.get(url, timeout=8, headers={"User-Agent": "TipsBot/1.0 (contact@example.com)"})
        if resp.status_code == 200:
            data = resp.json()
            extract = data.get("extract", "")
            if extract and len(extract) > 30:
                if len(extract) > 300:
                    extract = extract[:300].rsplit(' ', 1)[0] + "..."
                _scrape_cache[clean_term] = extract
                _scrape_cache[cache_key] = extract
                return extract
        # Si no encuentra, intentar con el primer significado relevante
        if len(words) > 2:
            time.sleep(0.8)
            short_term = ' '.join(words[:2])
            url2 = f"https://en.wikipedia.org/api/rest_v1/page/summary/{short_term.replace(' ', '_')}"
            resp2 = requests.get(url2, timeout=8, headers={"User-Agent": "TipsBot/1.0 (contact@example.com)"})
            if resp2.status_code == 200:
                extract2 = resp2.json().get("extract", "")
                if extract2 and len(extract2) > 30:
                    if len(extract2) > 300:
                        extract2 = extract2[:300].rsplit(' ', 1)[0] + "..."
                    _scrape_cache[clean_term] = extract2
                    _scrape_cache[cache_key] = extract2
                    return extract2
        # Fallback: usar Gemini para generar una definición rápida
        if GEMINI_API_KEY:
            try:
                from google import genai
                client = genai.Client(api_key=GEMINI_API_KEY)
                resp = client.models.generate_content(
                    model="gemini-2.5-flash",
                    contents=f"Define en 1 frase breve en español qué es: {clean_term}. Solo la definición, sin emojis.",
                )
                definition = resp.text.strip()
                if definition and len(definition) > 20:
                    _scrape_cache[clean_term] = definition
                    _scrape_cache[cache_key] = definition
                    return definition
            except Exception:
                pass
        # Último fallback: generar una definición simple basada en el título
        # Intentar extraer el concepto principal del título
        simple_parts = clean_term.split(" — ", 1)
        main_concept = simple_parts[0].strip()
        if len(main_parts) > 1:
            desc = main_parts[1].strip()
            simple_def = f"{desc}. {main_concept} es un concepto técnico utilizado en programación y desarrollo de software."
        else:
            simple_def = f"{main_concept} es un concepto técnico utilizado en programación y desarrollo de software."
        _scrape_cache[clean_term] = simple_def
        return simple_def
    except Exception:
        pass
    return None


def format_tip_message(tip, index):
    cat = tip.get("cat", "")
    emoji = CAT_EMOJI.get(cat, "?")
    nombre = CAT_NAMES.get(cat, cat)
    title = tip.get("title", "")
    tip_type = tip.get("type", "tip")
    label = TYPE_LABEL.get(tip_type, "💡 Tip")

    if tip_type == "ai_trick":
        tool = tip.get("tool") or nombre
        lines = [f"{index}. {label} 🤖 *{tool}*"]
        if title:
            lines.append(f"   {title}")
        body = tip.get("body", "")
        if body:
            lines.append(f"   {body}")
        if tip.get("mala") and tip.get("buena"):
            lines.append(f"   ❌ _Mala práct.:_ {tip['mala']}")
            lines.append(f"   ✅ _Buena práct.:_ {tip['buena']}")
        if tip.get("workflow"):
            lines.append(f"   ⚙️ _Workflow:_ {tip['workflow']}")
        if tip.get("url"):
            lines.append(f"   🔗 {tip['url']}")
        return "\n".join(lines)

    has_summary = tip_type == "concepto" and tip.get("summary", "").strip()
    title_part = f": {title}" if title and not has_summary else ""
    lines = [f"{index}. {label} {emoji} *{nombre}*{title_part}"]

    if tip_type == "concepto":
        summary = tip.get("summary", "")
        if summary:
            lines.append(f"   ▶️ *{title}* — {summary}")
        explanation = tip.get("explanation", "")
        if explanation:
            paragraphs = [p.strip() for p in explanation.split("\n\n") if p.strip()]
            if not paragraphs:
                paragraphs = [explanation]
            lines.append("   📖 *Explicación:*")
            for i, paragraph in enumerate(paragraphs):
                for line in paragraph.split("\n"):
                    lines.append(f"   {line}")
                if i < len(paragraphs) - 1:
                    lines.append("   ")
        code = tip.get("code_example", "")
        if code:
            lang = tip.get("language", "")
            lines.append(f"   ```{lang}")
            for line in code.split("\n"):
                lines.append(f"   {line}")
            lines.append(f"   ```")
        use_cases = tip.get("use_cases", [])
        if use_cases:
            lines.append(f"   💡 *Uso:* {', '.join(use_cases)}")
        if tip.get("interview_relevant"):
            iq = tip.get("interview_question", "")
            ia = tip.get("interview_answer", "")
            if iq:
                lines.append(f"   🎤 *Entrevista:* {iq}")
            if ia:
                lines.append(f"   💬 *Respuesta:* {ia}")
    else:
        body = tip.get("body", "")
        if not body:
            body = scrape_definition(title)
        if body:
            lines.append(f"   {body}")
        else:
            lines.append(f"   {title}")
        if tip.get("mala") and tip.get("buena"):
            lines.append(f"   ❌ _Mala práct.:_ {tip['mala']}")
            lines.append(f"   ✅ _Buena práct.:_ {tip['buena']}")

    return "\n".join(lines)


def build_daily_message(tips):
    greeting = _get_time_greeting(datetime.now())
    now = datetime.now()
    date_str = now.strftime("%d/%m/%Y")
    header = f"{greeting} — {date_str}\n{'─' * 28}"

    tips_only = [t for t in tips if t.get("type") not in ("concepto", "ai_trick")]
    ai_tricks = [t for t in tips if t.get("type") == "ai_trick"]
    concepts_only = [
        t for t in tips
        if t.get("type") == "concepto" and t.get("cat") != "antipatrones"
    ]
    antipatterns_only = [
        t for t in tips
        if t.get("type") == "concepto" and t.get("cat") == "antipatrones"
    ]

    body_parts = []
    idx = 1

    for tip in tips_only:
        body_parts.append(format_tip_message(tip, idx))
        body_parts.append("")
        idx += 1

    if ai_tricks:
        body_parts.append("🤖 *TRUCOS DE HERRAMIENTAS IA*")
        body_parts.append("━" * 28)
        for trick in ai_tricks:
            body_parts.append(format_tip_message(trick, idx))
            body_parts.append("")
            idx += 1

    if antipatterns_only:
        body_parts.append("⚠️ *ANTIPATRONES (IA + PROGRAMACIÓN)*")
        body_parts.append("━" * 28)
        for ap in antipatterns_only:
            body_parts.append(format_tip_message(ap, idx))
            body_parts.append("")
            idx += 1

    if concepts_only:
        body_parts.append("📘 *CONCEPTOS DE PROGRAMACIÓN*")
        body_parts.append("━" * 28)
        for concept in concepts_only:
            body_parts.append(format_tip_message(concept, idx))
            body_parts.append("")
            idx += 1

    body = "\n".join(body_parts)
    tip_count = sum(1 for t in tips if t.get("type") == "tip")
    trick_count = sum(1 for t in tips if t.get("type") == "trick")
    concept_count = len(concepts_only)
    ap_count = len(antipatterns_only)
    ai_trick_count = len(ai_tricks)
    footer_parts = []
    if tip_count:
        footer_parts.append(f"💡 {tip_count} tips")
    if trick_count:
        footer_parts.append(f"⚡ {trick_count} tricks")
    if ai_trick_count:
        footer_parts.append(f"🤖 {ai_trick_count} de herramientas IA")
    if ap_count:
        footer_parts.append(f"⚠️ {ap_count} antipatrones")
    if concept_count:
        footer_parts.append(f"📘 {concept_count} conceptos")
    footer_parts.append(f"Total: {len(tips)}")
    footer = " · ".join(footer_parts)

    return header + "\n\n" + body + "\n\n" + footer


def _get_time_greeting(now):
    hour = now.hour
    if 5 <= hour < 12:
        return "*Buenos días*"
    elif 12 <= hour < 19:
        return "*Buenas tardes*"
    else:
        return "*Buenas noches*"


def send_telegram(text):
    if not BOT_TOKEN or not CHAT_ID:
        print("⚠️  TIPS_BOT_TOKEN o TIPS_CHAT_ID no configurados.")
        print("   Configura las variables de entorno o usa --dry-run.")
        return False

    try:
        resp = _client.send_message(text, parse_mode="Markdown", disable_web_page_preview=True, timeout=30)
        if resp is None:
            return False
        if resp.status_code == 200:
            print("✅ Mensaje enviado a Telegram.")
            return True
        else:
            print(f"❌ Error Telegram ({resp.status_code}): {resp.text}")
            return False
    except Exception as e:
        print(f"❌ Error de conexión: {e}")
        return False


def main():
    dry_run = "--dry-run" in sys.argv
    list_cats = "--list-categories" in sys.argv
    show_stats = "--stats" in sys.argv

    if list_cats:
        print("📂 Categorías disponibles:")
        for cat in sorted(ALL_CATEGORIES):
            emoji = CAT_EMOJI.get(cat, "?")
            name = CAT_NAMES.get(cat, cat)
            print(f"   {emoji} {cat}: {name}")
        print(f"\n   Total: {len(ALL_CATEGORIES)} categorías")
        return

    if not DB_PATH.exists():
        print(f"❌ No se encontró la base de datos: {DB_PATH}")
        sys.exit(1)

    database = load_database()
    concepts_db = load_concepts_database()
    antipatterns_db = load_antipatterns_database()
    history = load_history()
    sent_titles = history.get("sent_titles", [])

    if show_stats:
        db_tips_count = sum(1 for t in database['tips'] if t.get('type') == 'tip')
        db_tricks_count = sum(1 for t in database['tips'] if t.get('type') == 'trick')
        concepts_count = len(concepts_db.get('concepts', []))
        print(f"📊 Estadísticas del sistema de tips:")
        print(f"   Tips en DB: {len(database['tips'])} ({db_tips_count} tips + {db_tricks_count} tricks)")
        print(f"   Conceptos en DB: {concepts_count}")
        print(f"   Antipatrones en DB: {len(antipatterns_db.get('concepts', []))}")
        print(f"   Tips enviados (total): {len(sent_titles)}")
        print(f"   Herramientas IA con truco enviado: {len(history.get('sent_ai_tools', []))}")
        print(f"   Pool herramientas IA: {len(load_ai_tools_pool())}")
        print(f"   DB agotada: {'Sí' if history.get('db_exhausted') else 'No'}")
        print(f"   Última ejecución: {history.get('last_run', 'Nunca')}")
        print(f"   Total ejecuciones: {history.get('total_runs', 0)}")
        print(f"   Categorías disponibles: {len(ALL_CATEGORIES)}")
        news = load_recent_news(1)
        tools = load_recent_tools(1)
        print(f"   Noticias en DB: {len(news)} recientes cargadas")
        print(f"   Tools en DB: {len(tools)} recientes cargadas")
        return

    categories = select_random_categories(6)
    print(f"📂 Categorías de este batch: {', '.join(categories)}")

    db_exhausted = history.get("db_exhausted", False)

    if db_exhausted:
        print("🔄 DB agotada. Generando tips + conceptos con Gemini...")
        gemini_tips = generate_tips_gemini(5, categories, sent_titles)
        if gemini_tips:
            for t in gemini_tips:
                t["source"] = "gemini"
        else:
            gemini_tips = []
        gemini_concepts = generate_concepts_gemini(3, categories, sent_titles)
        if gemini_concepts:
            for c in gemini_concepts:
                c["source"] = "gemini"
        else:
            gemini_concepts = []
        db_tips = select_tips_from_db(database, history, 5, tip_type="tip")
        db_tricks = select_tips_from_db(database, history, 5, tip_type="trick")
        db_concepts = select_concepts_from_db(concepts_db, sent_titles, categories, 5)
        for c in db_concepts:
            c["source"] = "db"
        tips_gemini = mix_tips(gemini_tips, db_tips + db_tricks, total=5)
        all_concepts = gemini_concepts + db_concepts
        all_concepts = all_concepts[:5]
        tips = tips_gemini + all_concepts
        random.shuffle(tips)
    else:
        print("🔄 Generando tips + tricks + conceptos (Gemini + DB)...")
        gemini_tips = generate_tips_gemini(5, categories, sent_titles)
        if gemini_tips:
            for t in gemini_tips:
                t["source"] = "gemini"
        else:
            gemini_tips = []
        gemini_concepts = generate_concepts_gemini(3, categories, sent_titles)
        if gemini_concepts:
            for c in gemini_concepts:
                c["source"] = "gemini"
        else:
            gemini_concepts = []
        db_tips = select_tips_from_db(database, history, 5, tip_type="tip")
        db_tricks = select_tips_from_db(database, history, 5, tip_type="trick")
        db_concepts = select_concepts_from_db(concepts_db, sent_titles, categories, 5)
        for c in db_concepts:
            c["source"] = "db"
        tips_gemini = mix_tips(gemini_tips, db_tips + db_tricks, total=5)
        all_concepts = gemini_concepts + db_concepts
        all_concepts = all_concepts[:5]
        tips = tips_gemini + all_concepts
        random.shuffle(tips)

    # Trucos sobre herramientas de IA (pool ai_tools + Gemini/fallback)
    ai_tool_tricks = generate_ai_tool_tricks(
        count=3,
        sent_titles=sent_titles,
        sent_tools=history.get("sent_ai_tools", []),
    )
    if ai_tool_tricks:
        tips = tips + ai_tool_tricks

    # Antipatrones de IA + programación (DB curada, sin reciclar)
    ap_selected = select_antipatterns(antipatterns_db, sent_titles, count=2)
    if ap_selected:
        print(f"⚠️  Antipatrones: {len(ap_selected)}")
        tips = tips + ap_selected

    message = build_daily_message(tips)

    print(f"\n📋 Selección ({len(tips)}):")
    for i, tip in enumerate(tips, 1):
        emoji = CAT_EMOJI.get(tip.get("cat", ""), "?")
        src = tip.get("source", "db")
        t = (
            "⚠️" if tip.get("cat") == "antipatrones"
            else "🤖" if tip.get("type") == "ai_trick"
            else "💡" if tip.get("type") == "tip"
            else "⚡" if tip.get("type") == "trick"
            else "📘"
        )
        name = tip.get("tool") or tip.get("title", "?")
        print(f"   {i}. {t} {emoji} [{tip.get('cat', '?')}] {name} ({src})")

    if dry_run:
        print("\n--- VISTA PREVIA (dry-run) ---\n")
        print(message)
        print("\n--- FIN VISTA PREVIA ---")
        return

    if send_telegram(message):
        for tip in tips:
            title = tip.get("title", "")
            if title and title not in sent_titles:
                history["sent_titles"].append(title)
            if tip.get("type") == "ai_trick":
                tool = (tip.get("tool") or "").strip()
                sent_tools_hist = history.setdefault("sent_ai_tools", [])
                if tool and tool not in sent_tools_hist:
                    sent_tools_hist.append(tool)
        history["last_run"] = datetime.now().isoformat()
        history["total_runs"] = history.get("total_runs", 0) + 1
        if not db_exhausted and len(database["tips"]) > 0:
            db_sent = sum(1 for t in tips if t.get("source") != "gemini")
            if db_sent > 0:
                remaining = len([t for t in database["tips"]
                                 if t["title"] not in set(history["sent_titles"])])
                if remaining == 0:
                    history["db_exhausted"] = True
                    print("🔄 DB estática agotada. A partir de ahora solo Gemini.")
        save_history(history)
        print(f"📊 Total tips enviados: {len(history['sent_titles'])}")


if __name__ == "__main__":
    main()
