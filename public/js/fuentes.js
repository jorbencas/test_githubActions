/* ═══════════════════════════════════════════════════════════════
   Gestor de Fuentes — Tech Pulse (visor de solo lectura)
   Lee public/data/fuentes.json (snapshot generado desde FUENTES
   en scripts/utils/constants_sources.py). Sin edición: los
   cambios se hacen en el repo y la web los muestra al recargar.
   ═══════════════════════════════════════════════════════════════ */
'use strict';

const THEME_KEY = 'fuentes_theme';
const UI_KEY = 'fuentes_ui_v1';
const OLD_LS_KEY = 'fuentes_web_v1';   // borradores de la vieja versión editable
const DATA_URL = 'data/fuentes.json';

let fuentes = {};        // datos del repo (solo lectura)
let cargadoEn = null;

// Filtros y orden
let query = '';
let filterType = 'todas';
let filterProy = 'todas';
let sortMode = 'nombre-az';
let onlyRss = false;
let onlyQuick = false;

// Preferencias de UI (vista, grupos plegados) — solo interfaz
let ui = { view: 'tabla', collapsed: {} };

/* ── Tema ───────────────────────────────────────────────────── */
const themeBtn = document.getElementById('theme-toggle');

function applyTheme(theme) {
    document.documentElement.setAttribute('data-theme', theme);
    themeBtn.textContent = theme === 'dark' ? '☀️' : '🌙';
    try { localStorage.setItem(THEME_KEY, theme); } catch (_) {}
}

themeBtn.addEventListener('click', () => {
    const cur = document.documentElement.getAttribute('data-theme');
    applyTheme(cur === 'dark' ? 'light' : 'dark');
});

(function initTheme() {
    let saved = null;
    try { saved = localStorage.getItem(THEME_KEY); } catch (_) {}
    applyTheme(saved === 'light' ? 'light' : 'dark');
})();

/* ── Preferencias de UI ─────────────────────────────────────── */
function loadUi() {
    try {
        const raw = localStorage.getItem(UI_KEY);
        if (raw) {
            const data = JSON.parse(raw);
            if (data && typeof data === 'object') {
                ui = Object.assign(ui, data);
                if (!ui.collapsed || typeof ui.collapsed !== 'object') ui.collapsed = {};
            }
        }
    } catch (_) {}
}

function saveUi() {
    try { localStorage.setItem(UI_KEY, JSON.stringify(ui)); } catch (_) {}
}

try { localStorage.removeItem(OLD_LS_KEY); } catch (_) {}
loadUi();

/* ── Utilidades ─────────────────────────────────────────────── */
const $ = (id) => document.getElementById(id);

function escapeHtml(s) {
    return String(s).replace(/[&<>"']/g, (c) => ({
        '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
    }[c]));
}

function toast(msg, kind = 'ok') {
    const el = $('toast');
    el.textContent = msg;
    el.className = 'toast ' + kind;
    el.hidden = false;
    void el.offsetWidth;
    el.classList.add('show');
    clearTimeout(toast._t);
    toast._t = setTimeout(() => {
        el.classList.remove('show');
        setTimeout(() => { el.hidden = true; }, 250);
    }, 2600);
}

function primaryUrl(info) {
    return info.url || info.rss || info.yt || '';
}

function isSafeUrl(u) {
    return /^https?:\/\//i.test(u);
}

function hasSubtipo(info, prefix) {
    return typeof info.subtipo === 'string' && info.subtipo.startsWith(prefix);
}

function matchesType(info, type) {
    switch (type) {
        case 'web': return !!info.url && !hasSubtipo(info, 'github');
        case 'yt': return !!info.yt;
        case 'rss': return !!info.rss;
        case 'github': return hasSubtipo(info, 'github') || info.subtipo === 'awesome';
        case 'herramienta': return info.tipo === 'herramienta';
        default: return true;
    }
}

/* ── Proyectos (etiqueta derivada de los campos de la fuente) ─ */
const PROYECTOS = {
    tech:         { label: '📰 Noticias tech',    cls: 'proy-tech',    aliases: 'noticias tech news' },
    herramientas: { label: '🛠 Herramientas/dev', cls: 'proy-herr',    aliases: 'herramientas tools dev github awesome producthunt' },
    cine:         { label: '🎬 Películas/series', cls: 'proy-cine',    aliases: 'cine peliculas pelicula series serie film estrenos television tv' },
    otros:        { label: '📚 Otros/recursos',   cls: 'proy-otros',   aliases: 'otros recursos resources blog' },
};
const PROY_ORDER = ['tech', 'herramientas', 'cine', 'otros'];

const CINE_RE = /(^|[^\w])(cines?|pel[ií]culas?|series?|netflix|trailers?|estrenos?|tvmaze|formulatv|sensacine|filmaffinity|filmin|imdb|tmdb)(?![\w])/i;

function proyectoDe(name, info) {
    if (info.proyecto && PROYECTOS[info.proyecto]) return info.proyecto;
    if (info.tipo === 'herramienta') return 'herramientas';
    if (info.tipo === 'recurso_blog') return 'otros';
    const hay = `${name} ${info.url || ''} ${info.rss || ''} ${info.yt || ''}`;
    if (CINE_RE.test(hay)) return 'cine';
    if (info.url || info.rss || info.yt) return 'tech';
    return 'otros';
}

/* ── Selección (filtros + orden) ────────────────────────────── */
function matchesQuery(name, info) {
    if (!query) return true;
    const proy = PROYECTOS[proyectoDe(name, info)];
    const hay = (name + ' ' + Object.values(info).join(' ') + ' ' + proy.label + ' ' + proy.aliases).toLowerCase();
    return hay.includes(query);
}

function tipoRank(info) {
    if (matchesType(info, 'web')) return 0;
    if (matchesType(info, 'rss')) return 1;
    if (matchesType(info, 'yt')) return 2;
    if (matchesType(info, 'github')) return 3;
    if (matchesType(info, 'herramienta')) return 4;
    return 5;
}

function comparar(a, b) {
    const [na, ia] = a, [nb, ib] = b;
    switch (sortMode) {
        case 'nombre-za': return nb.localeCompare(na, 'es');
        case 'tipo': {
            const ra = tipoRank(ia), rb = tipoRank(ib);
            return ra !== rb ? ra - rb : na.localeCompare(nb, 'es');
        }
        case 'enlace': {
            const ha = primaryUrl(ia) ? 0 : 1;
            const hb = primaryUrl(ib) ? 0 : 1;
            return ha !== hb ? ha - hb : na.localeCompare(nb, 'es');
        }
        default: return na.localeCompare(nb, 'es');
    }
}

function seleccionadas() {
    return Object.entries(fuentes).filter(([name, info]) =>
        matchesType(info, filterType) &&
        (filterProy === 'todas' || proyectoDe(name, info) === filterProy) &&
        (!onlyRss || !!info.rss) &&
        (!onlyQuick || !!info.quick) &&
        matchesQuery(name, info)
    ).sort(comparar);
}

/* ── Estadísticas (totales del repo) ────────────────────────── */
function renderStats() {
    const entries = Object.values(fuentes);
    const count = (fn) => entries.filter(fn).length;
    const stats = [
        ['Total', entries.length],
        ['🌐 Web', count((i) => matchesType(i, 'web'))],
        ['▶️ YouTube', count((i) => matchesType(i, 'yt'))],
        ['📡 RSS', count((i) => matchesType(i, 'rss'))],
        ['🐙 GitHub', count((i) => matchesType(i, 'github'))],
        ['🛠 Herramientas', count((i) => matchesType(i, 'herramienta'))],
    ];
    $('stats').innerHTML = stats
        .map(([label, n]) => `<div class="stat"><b>${n}</b><span>${label}</span></div>`)
        .join('');
}

/* ── Chips de proyecto (con conteos) ────────────────────────── */
function renderProyChips() {
    const counts = { tech: 0, herramientas: 0, cine: 0, otros: 0 };
    for (const name of Object.keys(fuentes)) counts[proyectoDe(name, fuentes[name])]++;

    const chips = [
        `<button class="chip${filterProy === 'todas' ? ' active' : ''}" data-proy="todas" type="button" aria-pressed="${filterProy === 'todas'}">Todas <b>${Object.keys(fuentes).length}</b></button>`,
        ...PROY_ORDER.map((p) => {
            const meta = PROYECTOS[p];
            const active = filterProy === p;
            return `<button class="chip${active ? ' active' : ''}" data-proy="${p}" type="button" aria-pressed="${active}">${meta.label} <b>${counts[p]}</b></button>`;
        }),
    ];
    $('proy-filters').innerHTML = chips.join('');

    $('proy-filters').querySelectorAll('.chip').forEach((chip) => {
        chip.addEventListener('click', () => {
            filterProy = chip.dataset.proy;
            renderProyChips();
            render();
        });
    });
}

/* ── Badges ─────────────────────────────────────────────────── */
function badgesFor(info) {
    const out = [];
    if (info.url && !hasSubtipo(info, 'github')) out.push('<span class="badge badge-web">🌐 web</span>');
    if (info.yt) out.push('<span class="badge badge-yt">▶️ yt</span>');
    if (info.rss) out.push('<span class="badge badge-rss">📡 rss</span>');
    if (hasSubtipo(info, 'github') || info.subtipo === 'awesome') out.push('<span class="badge badge-gh">🐙 github</span>');
    if (info.tipo === 'herramienta') out.push('<span class="badge badge-tool">🛠 herramienta</span>');
    if (info.tipo === 'noticia') out.push('<span class="badge badge-news">📰 noticia</span>');
    if (info.quick) out.push('<span class="badge badge-quick">⚡ quick</span>');
    if (info.solo_tech) out.push('<span class="badge badge-solo">🎯 solo tech</span>');
    if (info.subtipo && info.subtipo !== 'awesome' && !hasSubtipo(info, 'github')) {
        out.push(`<span class="badge badge-sub">${escapeHtml(info.subtipo)}</span>`);
    }
    return out.join('');
}

/* ── Grupos (agrupación por proyecto) ───────────────────────── */
function urlCell(info) {
    const url = primaryUrl(info);
    if (url && isSafeUrl(url)) {
        return `<a class="f-url" href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer" title="${escapeHtml(url)}" onclick="event.stopPropagation()">${escapeHtml(url)}</a>`;
    }
    return '<span class="f-url muted">—</span>';
}

function rowHtml(name, info) {
    return `<tr data-name="${escapeHtml(name)}" tabindex="0" aria-label="${escapeHtml(name)}">
        <td class="f-name">${escapeHtml(name)}</td>
        <td class="badges">${badgesFor(info)}</td>
        <td class="f-url-cell">${urlCell(info)}</td>
        <td class="col-actions"><button class="btn-detail" type="button" data-detail="${escapeHtml(name)}">Ver →</button></td>
    </tr>`;
}

function cardHtml(name, info) {
    const url = primaryUrl(info);
    return `<article class="card" data-name="${escapeHtml(name)}" tabindex="0" aria-label="${escapeHtml(name)}">
        <h4 class="card-name">${escapeHtml(name)}</h4>
        <div class="badges">${badgesFor(info)}</div>
        <p class="card-url" title="${escapeHtml(url)}">${url ? escapeHtml(url) : '<span class="muted">sin enlace</span>'}</p>
    </article>`;
}

function groupHtml(proy, items) {
    const meta = PROYECTOS[proy];
    const collapsed = !!ui.collapsed[proy];
    const total = Object.keys(fuentes).length;
    const pct = total ? Math.round((items.length / total) * 100) : 0;
    const body = ui.view === 'tarjetas'
        ? `<div class="cards">${items.map(([n, i]) => cardHtml(n, i)).join('')}</div>`
        : `<div class="table-wrap"><table class="fuentes-table">
                <thead><tr>
                    <th scope="col">Nombre</th>
                    <th scope="col">Tipos</th>
                    <th scope="col">Enlace</th>
                    <th scope="col" class="col-actions">Detalle</th>
                </tr></thead>
                <tbody>${items.map(([n, i]) => rowHtml(n, i)).join('')}</tbody>
            </table></div>`;

    return `<section class="group${collapsed ? ' collapsed' : ''}" data-proy="${proy}">
        <button class="group-head" type="button" aria-expanded="${!collapsed}" data-group="${proy}">
            <span class="chev" aria-hidden="true">▾</span>
            <span class="badge proy ${meta.cls}">${meta.label}</span>
            <span class="group-count">${items.length}</span>
            <span class="group-meta">${pct}% del total</span>
        </button>
        <div class="group-body">${body}</div>
    </section>`;
}

function render() {
    const seleccion = seleccionadas();
    const total = Object.keys(fuentes).length;

    $('search-count').textContent = seleccion.length === total
        ? `${total} fuentes`
        : `Mostrando ${seleccion.length} de ${total} fuentes`;

    const groupsBox = $('groups');
    const emptyBox = $('empty');

    if (seleccion.length === 0) {
        groupsBox.innerHTML = '';
        emptyBox.hidden = false;
        emptyBox.querySelector('p').textContent = total === 0
            ? 'El snapshot está vacío.'
            : 'No hay fuentes que coincidan con los filtros.';
        updateCollapseBtn();
        return;
    }
    emptyBox.hidden = true;

    const porProy = {};
    for (const p of PROY_ORDER) porProy[p] = [];
    for (const par of seleccion) {
        const proy = proyectoDe(par[0], par[1]);
        (porProy[proy] || (porProy[proy] = [])).push(par);
    }

    groupsBox.innerHTML = PROY_ORDER
        .filter((p) => porProy[p] && porProy[p].length > 0)
        .map((p) => groupHtml(p, porProy[p]))
        .join('');

    updateCollapseBtn();
}

function updateCollapseBtn() {
    const anyExpanded = [...document.querySelectorAll('.group')].some((g) => !g.classList.contains('collapsed'));
    $('btn-collapse-all').textContent = anyExpanded ? '⊟ Plegar todo' : '⊞ Desplegar todo';
}

/* ── Interacción con los grupos ─────────────────────────────── */
function toggleGroup(proy, section) {
    const collapsed = section.classList.toggle('collapsed');
    ui.collapsed[proy] = collapsed;
    saveUi();
    const head = section.querySelector('.group-head');
    if (head) head.setAttribute('aria-expanded', String(!collapsed));
    updateCollapseBtn();
}

$('groups').addEventListener('click', (e) => {
    const head = e.target.closest('.group-head');
    if (head) { toggleGroup(head.dataset.group, head.closest('.group')); return; }
    if (e.target.closest('a')) return;
    const detail = e.target.closest('[data-detail]');
    if (detail) { openModal(detail.dataset.detail); return; }
    const row = e.target.closest('[data-name]');
    if (row) openModal(row.dataset.name);
});

$('groups').addEventListener('keydown', (e) => {
    if (e.key !== 'Enter' && e.key !== ' ') return;
    const row = e.target.closest('[data-name]');
    if (row && e.target === row) {
        e.preventDefault();
        openModal(row.dataset.name);
    }
});

$('btn-collapse-all').addEventListener('click', () => {
    const groups = [...document.querySelectorAll('.group')];
    const anyExpanded = groups.some((g) => !g.classList.contains('collapsed'));
    groups.forEach((g) => {
        const proy = g.dataset.proy;
        ui.collapsed[proy] = anyExpanded;
        g.classList.toggle('collapsed', anyExpanded);
        const head = g.querySelector('.group-head');
        if (head) head.setAttribute('aria-expanded', String(!anyExpanded));
    });
    saveUi();
    updateCollapseBtn();
});

/* ── Vista tabla / tarjetas ─────────────────────────────────── */
document.querySelectorAll('.view-btn').forEach((btn) => {
    if (btn.dataset.view === ui.view) {
        document.querySelectorAll('.view-btn').forEach((b) => {
            b.classList.toggle('active', b === btn);
            b.setAttribute('aria-pressed', String(b === btn));
        });
    }
    btn.addEventListener('click', () => {
        ui.view = btn.dataset.view;
        saveUi();
        document.querySelectorAll('.view-btn').forEach((b) => {
            const on = b === btn;
            b.classList.toggle('active', on);
            b.setAttribute('aria-pressed', String(on));
        });
        render();
    });
});

/* ── Filtros del sidebar ────────────────────────────────────── */
document.querySelectorAll('#type-filters .chip').forEach((chip) => {
    chip.addEventListener('click', () => {
        document.querySelectorAll('#type-filters .chip').forEach((c) => {
            c.classList.remove('active');
            c.setAttribute('aria-pressed', 'false');
        });
        chip.classList.add('active');
        chip.setAttribute('aria-pressed', 'true');
        filterType = chip.dataset.type;
        render();
    });
});

document.querySelectorAll('#sort-options .sort-opt').forEach((opt) => {
    if (opt.dataset.sort === sortMode) {
        document.querySelectorAll('#sort-options .sort-opt').forEach((o) => {
            o.classList.toggle('active', o === opt);
            o.setAttribute('aria-checked', String(o === opt));
        });
    }
    opt.addEventListener('click', () => {
        sortMode = opt.dataset.sort;
        document.querySelectorAll('#sort-options .sort-opt').forEach((o) => {
            const on = o === opt;
            o.classList.toggle('active', on);
            o.setAttribute('aria-checked', String(on));
        });
        render();
    });
});

let searchTimer = null;
$('search').addEventListener('input', (e) => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => {
        query = e.target.value.trim().toLowerCase();
        render();
    }, 120);
});

$('only-rss').addEventListener('change', (e) => { onlyRss = e.target.checked; render(); });
$('only-quick').addEventListener('change', (e) => { onlyQuick = e.target.checked; render(); });

/* ── Sidebar móvil ──────────────────────────────────────────── */
const sidebar = $('sidebar');
const backdrop = $('sidebar-backdrop');

function setSidebar(open) {
    sidebar.classList.toggle('open', open);
    backdrop.hidden = !open;
    $('btn-filters').setAttribute('aria-expanded', String(open));
    document.body.classList.toggle('no-scroll', open);
}

$('btn-filters').addEventListener('click', () => setSidebar(!sidebar.classList.contains('open')));
$('btn-filters-close').addEventListener('click', () => setSidebar(false));
backdrop.addEventListener('click', () => setSidebar(false));
window.addEventListener('resize', () => {
    if (window.innerWidth >= 1024) setSidebar(false);
});

/* ── Modal de detalle ───────────────────────────────────────── */
const modal = $('detail-modal');

function campo(label, value, mono) {
    if (value === undefined || value === null || value === '' || value === false) return '';
    const cls = mono ? ' class="mono"' : '';
    return `<div class="detail-row"><dt>${escapeHtml(label)}</dt><dd${cls}>${escapeHtml(String(value))}</dd></div>`;
}

function openModal(name) {
    const info = fuentes[name];
    if (!info) return;

    const proy = PROYECTOS[proyectoDe(name, info)];
    const url = primaryUrl(info);

    let html = `<dl class="detail-list">`;
    html += `<div class="detail-row"><dt>Fuente</dt><dd class="strong">${escapeHtml(name)}</dd></div>`;
    html += `<div class="detail-row"><dt>Proyecto</dt><dd><span class="badge proy ${proy.cls}">${proy.label}</span></dd></div>`;
    html += `<div class="detail-row"><dt>Tipos</dt><dd class="badges">${badgesFor(info) || '<span class="muted">—</span>'}</dd></div>`;
    html += campo('URL', info.url, true);
    html += campo('RSS', info.rss, true);
    html += campo('YouTube', info.yt, true);
    html += campo('Selector CSS', info.selector, true);
    html += campo('Categoría', info.tipo);
    html += campo('Subtipo', info.subtipo);
    html += campo('Org GitHub', info.org);
    html += campo('Quick', info.quick ? 'sí' : '');
    html += campo('Solo tech', info.solo_tech ? 'sí' : '');
    html += campo('Proyecto (dato)', info.proyecto);
    html += `</dl>`;
    $('modal-body').innerHTML = html;

    let actions = '';
    if (url && isSafeUrl(url)) {
        actions += `<a class="btn btn-primary" href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer">Abrir enlace ↗</a>`;
        actions += `<button class="btn" type="button" id="btn-copy">Copiar enlace</button>`;
    }
    $('modal-actions').innerHTML = actions;

    const copyBtn = $('btn-copy');
    if (copyBtn) {
        copyBtn.addEventListener('click', async () => {
            try {
                await navigator.clipboard.writeText(url);
                toast('Enlace copiado', 'ok');
            } catch (_) {
                toast('No se pudo copiar', 'err');
            }
        });
    }

    modal.showModal();
}

$('modal-close').addEventListener('click', () => modal.close());
modal.addEventListener('click', (e) => { if (e.target === modal) modal.close(); });

/* ── Recargar ───────────────────────────────────────────────── */
function recargar() {
    toast('Recargando datos del repo…', 'ok');
    location.reload();
}
$('btn-reload').addEventListener('click', recargar);
$('btn-reload-side').addEventListener('click', recargar);

/* ── Init ───────────────────────────────────────────────────── */
(async function init() {
    try {
        const resp = await fetch(DATA_URL, { cache: 'no-cache' });
        if (!resp.ok) throw new Error('HTTP ' + resp.status);
        fuentes = await resp.json();
    } catch (err) {
        $('loading').innerHTML = '<span aria-hidden="true">⚠️</span><p>No se pudo cargar data/fuentes.json (' +
            escapeHtml(err.message) + '). ¿Estás abriendo la página en local? Sirve la carpeta con un servidor HTTP.</p>';
        return;
    }

    cargadoEn = new Date();
    $('loading').hidden = true;

    renderStats();
    renderProyChips();
    render();

    const fecha = cargadoEn.toLocaleString('es-ES', {
        day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit',
    });
    $('sync-info').textContent = `📦 ${Object.keys(fuentes).length} fuentes · cargadas ${fecha}`;
})();
