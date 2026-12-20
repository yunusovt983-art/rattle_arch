#!/usr/bin/env python3
"""Build the static Rattle Architecture site from Language/rattle/wiki.

No third-party Python dependencies.  Run from this directory:

    python3 build_site.py [--wiki PATH]

The generated HTML, JS data and static assets are what GitHub Pages serves.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import urllib.parse
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_WIKI = HERE.parents[1] / "Language" / "rattle"
WIKI = DEFAULT_WIKI
SITE = "https://yunusovt983-art.github.io/rattle_arch/"
REPO = "https://github.com/yunusovt983-art/rattle_arch"
WIKI_REPO = "https://github.com/yunusovt983-art/rattle"
UPSTREAM = "https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/"

GROUPS = {
    "architecture": {"label": "Архитектура", "color": "#0a788a"},
    "deep": {"label": "Deep Dives", "color": "#b8602c"},
    "concept": {"label": "Концепции", "color": "#6756b4"},
    "index": {"label": "Индексы", "color": "#98701c"},
    "research": {"label": "Исследования", "color": "#b34a5f"},
}
GROUP_ORDER = ["architecture", "deep", "concept", "index", "research"]
GROUP_FOR_DIR = {
    "Architecture": "architecture",
    "Deep Dives": "deep",
    "Concepts": "concept",
    "Indexes": "index",
    "Research": "research",
}
PAGES = [
    "index.html", "architecture.html", "navigation.html", "evidence.html",
    "atlas.html", "note.html",
]
NAV = [
    ("index.html", "index", "Обзор"),
    ("architecture.html", "architecture", "Контур"),
    ("navigation.html", "navigation", "Навигация"),
    ("evidence.html", "evidence", "Границы"),
    ("atlas.html", "atlas", "Атлас"),
]
PAGE_LABEL = {
    "index.html": "Обзор", "architecture.html": "Контур",
    "navigation.html": "Навигация", "evidence.html": "Границы",
    "atlas.html": "Атлас", "note.html": "Заметка",
}
CATEGORY_ORDER = GROUP_ORDER
CATEGORY_SLUGS = {
    "architecture": "architecture", "deep": "deep-dives",
    "concept": "concepts", "index": "indexes", "research": "research",
}
CATEGORY_SEO = {
    "architecture": {
        "title": "Архитектура Rattle — 12 заметок",
        "desc": "12 заметок об архитектуре Rattle: три артефакта, MIR, контракты AnTT, verified backend, bootstrap, TCB и x86-модель.",
        "h1": "АРХИТЕКТУРА",
    },
    "deep": {
        "title": "Deep Dives — 10 глубоких разборов Rattle",
        "desc": "10 глубоких разборов Rattle: от исходника до MIR, proof generation, backend presets, AnTT kernel, кеш, x86 runner, AST, Rust-хост и proof corpus.",
        "h1": "DEEP DIVES",
    },
    "concept": {
        "title": "Концепции Rattle — MIR, контракт, refinement, TCB",
        "desc": "4 базовые концепции Rattle: MIR, контракт и triple, backend refinement и trusted base — словарь, на котором держится весь сайт.",
        "h1": "КОНЦЕПЦИИ",
    },
    "index": {
        "title": "Индексы Rattle — Code, AST, модули и тесты",
        "desc": "8 индексов снимка Rattle: Code Index, Subsystem Map, Module Map, Crate Map, Logic Library, Test Map, AST Index и AST Deep Index.",
        "h1": "ИНДЕКСЫ",
    },
    "research": {
        "title": "Исследования Rattle — метод, границы, аудит",
        "desc": "6 исследований Rattle: метод и доказательность, Karpathy LLM Wiki, открытые вопросы, press coverage, source audit и second pass review.",
        "h1": "ИССЛЕДОВАНИЯ",
    },
}
LASTMOD = "2026-12-20"
IMAGE_ALT = "RATTLE ARCH — архитектура Rattle: контракты AnTT, формальная семантика MIR, verified backend и x86-модель"

SPECIAL = {
    "home": "index.html",
    "index": "atlas.html",
    "agents": "https://github.com/yunusovt983-art/rattle/blob/main/Language/rattle/AGENTS.md",
    "log": "https://github.com/yunusovt983-art/rattle/blob/main/Language/rattle/Log.md",
}

LOOKUP: dict[str, str] = {}
UNRESOLVED: list[tuple[str, str]] = []


def norm(s: str) -> str:
    return s.strip().lower().replace("_", " ").replace("ё", "е")


def slug_of(title: str) -> str:
    s = title.lower().replace("—", "-").replace("ё", "е")
    s = re.sub(r"[^0-9a-zа-я]+", "-", s).strip("-")
    return s


def parse_frontmatter(text: str):
    if text.startswith("---\n"):
        end = text.find("\n---", 4)
        if end != -1:
            return text[4:end], text[end + 4:].lstrip("\n")
    return "", text


def parse_aliases(fm: str) -> list[str]:
    out: list[str] = []
    lines = fm.splitlines()
    for i, line in enumerate(lines):
        if not line.startswith("aliases:"):
            continue
        rest = line.split(":", 1)[1].strip()
        if rest.startswith("["):
            rest = rest.strip("[]")
            out.extend(x.strip().strip("\"'") for x in rest.split(",") if x.strip())
        elif rest:
            out.append(rest.strip().strip("\"'"))
        for x in lines[i + 1:]:
            if x.startswith("  - "):
                out.append(x[4:].strip().strip("\"'"))
            elif x and not x.startswith(" "):
                break
    return out


def load_notes():
    global LOOKUP
    notes = []
    for folder, group in GROUP_FOR_DIR.items():
        for p in sorted((WIKI / folder).rglob("*.md")):
            text = p.read_text(encoding="utf-8")
            fm, body = parse_frontmatter(text)
            title = p.stem
            for line in fm.splitlines():
                if line.startswith("title:"):
                    title = line.split(":", 1)[1].strip().strip('"')
                    break
            note = {
                "slug": slug_of(title),
                "title": title,
                "rel": p.relative_to(WIKI).as_posix(),
                "body": body,
                "group": group,
                "aliases": parse_aliases(fm),
            }
            notes.append(note)
        # Append in group order.
    slugs = Counter(n["slug"] for n in notes)
    bad = [s for s, c in slugs.items() if c != 1]
    if bad:
        raise SystemExit(f"duplicate slugs: {bad}")
    for n in notes:
        LOOKUP[norm(n["title"])] = n["slug"]
        LOOKUP[norm(Path(n["rel"]).stem)] = n["slug"]
        for a in n["aliases"]:
            LOOKUP.setdefault(norm(a), n["slug"])
    return notes


WIKILINK = re.compile(r"\[\[([^\]\n]+)\]\]")
CODE = re.compile(r"(?ms)^```.*?^```\s*$|`[^`\n]*`")


def link_parts(inner: str):
    target, _, label = inner.partition("|")
    target = target.split("#", 1)[0].strip()
    label = (label or inner.split("#", 1)[0]).strip()
    return target, label


def convert_outside_code(text: str, fn):
    out = []
    pos = 0

    def call(seg):
        got = fn(seg)
        return "" if got is None else got

    for m in CODE.finditer(text):
        out.append(call(text[pos:m.start()]))
        out.append(m.group(0))
        pos = m.end()
    out.append(call(text[pos:]))
    return "".join(out)


def resolve_target(target: str):
    return LOOKUP.get(norm(target)) or LOOKUP.get(norm(target.split("/")[-1]))


def convert_wikilinks(text: str, *, collect: bool = False):
    def sub(seg: str):
        def one(m: re.Match):
            target, label = link_parts(m.group(1))
            key = norm(target)
            if key in SPECIAL and not collect:
                return f"[{label}]({SPECIAL[key]})"
            dst = resolve_target(target) if target else None
            if not dst:
                if not collect:
                    UNRESOLVED.append((target, label))
                return label
            return f"[{label}]({note_url(dst)})"
        return WIKILINK.sub(one, seg)
    return convert_outside_code(text, sub)


def extract_links(body: str):
    out = set()

    def scan(seg: str):
        for m in WIKILINK.finditer(seg):
            target, _ = link_parts(m.group(1))
            dst = resolve_target(target) if target else None
            if dst:
                out.add(dst)

    convert_outside_code(body, scan)
    return sorted(out)


def make_notes(notes):
    by_slug = {n["slug"]: n for n in notes}
    for n in notes:
        n["out"] = extract_links(n["body"])
        n["inn"] = []
    for n in notes:
        for dst in n["out"]:
            if dst in by_slug and n["slug"] != dst:
                by_slug[dst]["inn"].append(n["slug"])
    edges = set()
    for n in notes:
        for dst in n["out"]:
            if dst in by_slug and dst != n["slug"]:
                edges.add(tuple(sorted((n["slug"], dst))))
    deg = {n["slug"]: 0 for n in notes}
    for a, b in edges:
        deg[a] += 1
        deg[b] += 1
    return by_slug, edges, deg


def js_json(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def stamp(rel: str) -> str:
    return hashlib.sha256((HERE / rel).read_bytes()).hexdigest()[:12]


def vurl(rel: str) -> str:
    return f"{rel}?v={stamp(rel)}"


def note_url(slug: str) -> str:
    return f"note-{slug}.html"


def category_url(key: str) -> str:
    return f"categories/{CATEGORY_SLUGS[key]}/"


def site_url(path: str = "") -> str:
    return SITE + path


def js_string(value: str) -> str:
    return json.dumps(value, ensure_ascii=False).replace("</", "<\\/")


def ld_script(obj) -> str:
    return '<script type="application/ld+json">' + json.dumps(
        obj, ensure_ascii=False, separators=(",", ":"),
    ).replace("</", "<\\/") + '</script>'


def website_node():
    return {
        "@type": "WebSite", "@id": SITE + "#website",
        "url": SITE, "name": "Rattle — Архитектура",
        "alternateName": "RATTLE ARCH",
        "description": PAGE_META["index.html"]["desc"],
        "inLanguage": "ru-RU",
        "sameAs": [REPO, WIKI_REPO],
        "publisher": {"@type": "Organization", "name": "RATTLE ARCH",
                      "url": SITE, "sameAs": [REPO, WIKI_REPO]},
        "potentialAction": {
            "@type": "SearchAction",
            "target": {"@type": "EntryPoint",
                       "urlTemplate": SITE + "atlas.html?q={search_term_string}"},
            "query-input": "required name=search_term_string",
        },
    }


def site_nav_node():
    items = []
    for pos, (fn, key, label) in enumerate(NAV, 1):
        u = site_url("" if fn == "index.html" else fn)
        items.append({
            "@type": "ListItem", "position": pos, "name": label,
            "item": {"@type": "SiteNavigationElement",
                     "@id": u + "#nav-" + key,
                     "name": label, "url": u},
        })
    return {"@type": "ItemList", "@id": SITE + "#site-nav",
            "name": "Основная навигация", "numberOfItems": len(items),
            "itemListElement": items}


def breadcrumb_node(items, canonical):
    return {
        "@type": "BreadcrumbList", "@id": canonical + "#breadcrumb",
        "numberOfItems": len(items),
        "itemListElement": [
            {"@type": "ListItem", "position": i, "name": name, "item": u}
            for i, (name, u) in enumerate(items, 1)
        ],
    }


def item_list_node(node_id, name, entries):
    return {
        "@type": "ItemList", "@id": node_id, "name": name,
        "numberOfItems": len(entries),
        "itemListElement": [
            {"@type": "ListItem", "position": i, "name": title, "url": u}
            for i, (title, u) in enumerate(entries, 1)
        ],
    }


def jsonld_graph(canonical, title, desc, page_type="WebPage", crumbs=None,
                 main_entity_id=None, extra_nodes=None, article_section=None):
    webpage = {
        "@type": page_type,
        "@id": canonical + "#webpage",
        "url": canonical,
        "name": title,
        "description": desc,
        "isPartOf": {"@id": SITE + "#website"},
        "inLanguage": "ru-RU",
        "dateModified": LASTMOD,
        "isAccessibleForFree": True,
        "about": {"@type": "Thing",
                  "name": "Rattle — формально проверяемый язык и компилятор Anthropic (research preview)"},
        "primaryImageOfPage": {
            "@type": "ImageObject", "@id": SITE + "og.jpg", "url": SITE + "og.jpg",
            "width": 1200, "height": 630, "caption": IMAGE_ALT,
        },
    }
    if crumbs:
        webpage["breadcrumb"] = {"@id": canonical + "#breadcrumb"}
    if main_entity_id:
        webpage["mainEntity"] = {"@id": main_entity_id}
    nodes = [website_node(), webpage]
    if crumbs:
        nodes.append(breadcrumb_node(crumbs, canonical))
    if article_section:
        aid = canonical + "#article"
        article = {
            "@type": "TechArticle", "@id": aid, "headline": title,
            "description": desc, "url": canonical,
            "mainEntityOfPage": {"@id": canonical + "#webpage"},
            "isPartOf": {"@id": SITE + "#website"},
            "inLanguage": "ru-RU", "dateModified": LASTMOD,
            "articleSection": article_section,
            "about": {"@type": "Thing", "name": "Rattle / AnTT"},
        }
        nodes.append(article)
        webpage["mainEntity"] = {"@id": aid}
    nodes.append(site_nav_node())
    if extra_nodes:
        nodes.extend(extra_nodes)
    return ld_script({"@context": "https://schema.org", "@graph": nodes})


def note_excerpt(note, limit=155):
    text = note["body"]
    text = re.sub(r"(?ms)^```.*?^```\s*$", " ", text)
    text = re.sub(r"\A# .*\n+", "", text, count=1)
    text = WIKILINK.sub(lambda m: link_parts(m.group(1))[1], text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"\[source:[^\]]+\]", " ", text)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"`([^`]*)`", r"\1", text)
    text = re.sub(r"[*_>#|]+", " ", text)
    text = re.sub(r"\s+([,.;:!?])", r"\1", text)
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"\ATL;?\s*DR\.?\s*", "", text, flags=re.I)
    text = text.replace("…", "...")
    if len(text) > limit:
        cut = text.rfind(" ", 0, limit - 1)
        text = text[:cut if cut > 60 else limit - 1].rstrip(" ,;:.—-") + "…"
    return text


def note_description(note, deg):
    prefix = f"{note['title']}: "
    ex = note_excerpt(note, max(40, 158 - len(prefix)))
    if ex:
        return prefix + ex
    return f"{note['title']} — заметка вики RATTLE ARCH, {GROUPS[note['group']]['label']}, связей: {deg}."


def plural_notes(n):
    if n % 10 == 1 and n % 100 != 11:
        return "заметка"
    if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14):
        return "заметки"
    return "заметок"


def category_card(key, count):
    g = GROUPS[key]
    return (f'<a class="category-card" href="{category_url(key)}" style="--gc:{g["color"]}">'
            f'<span class="cc-label">{html.escape(g["label"])}</span>'
            f'<span class="cc-count">{count} <small>{plural_notes(count)}</small></span>'
            f'<span class="cc-arrow" aria-hidden="true">→</span></a>')


def note_card(note, deg, prefix=""):
    g = GROUPS[note["group"]]
    return (f'<a class="atlas-card" href="{prefix}{note_url(note["slug"])}">'
            f'<span class="ac-group" style="--gc:{g["color"]}">{html.escape(g["label"])} <i></i></span>'
            f'<h3>{html.escape(note["title"])} <span class="ac-arrow">→</span></h3>'
            f'<p>{deg} связей · {html.escape(note["rel"])}</p></a>')


def note_page_body(note, deg):
    body = (HERE / "src" / "page_note.html").read_text(encoding="utf-8").strip()
    title = html.escape(note["title"])
    body = body.replace(">Загрузка…</h1>", ">" + title + "</h1>", 1)
    body = body.replace("RATTLE ARCH · заметка",
                        html.escape(GROUPS[note["group"]]["label"]) + " · " + html.escape(note["rel"]), 1)
    excerpt = html.escape(note_excerpt(note, 360))
    if excerpt:
        body = body.replace('<p class="note-loading">Читаю атлас…</p>',
                            '<p class="note-loading">Читаю атлас…</p><p>' + excerpt + '</p>', 1)
    label = html.escape(GROUPS[note["group"]]["label"])
    crumbs_html = (
        f'<nav class="crumbs note-crumbs" aria-label="Хлебные крошки">'
        f'<a href="index.html">RATTLE ARCH</a><i>›</i><a href="atlas.html">Атлас</a>'
        f'<i>›</i><a href="{category_url(note["group"])}">{label}</a>'
        f'<i>›</i><span>{title}</span></nav>\n'
    )
    old_backlink = '<a class="backlink" href="atlas.html">← Все заметки</a>'
    if old_backlink in body:
        return body.replace(old_backlink, crumbs_html, 1)
    return crumbs_html + body


def write_data(notes, edges, deg):
    by = {n["slug"]: n for n in notes}
    groups = []
    for key in GROUP_ORDER:
        xs = [n for n in notes if n["group"] == key]
        groups.append({
            "k": key, "label": GROUPS[key]["label"],
            "color": GROUPS[key]["color"], "count": len(xs),
        })
    graph = {
        "groups": groups,
        "nodes": [{"id": n["slug"], "t": n["title"], "g": n["group"], "d": deg[n["slug"]]} for n in notes],
        "links": [list(e) for e in sorted(edges)],
    }
    (HERE / "assets" / "graph-data.js").write_text(
        "window.RATTLE_GRAPH = " + js_json(graph) + ";\n", encoding="utf-8")

    payload = {}
    for n in notes:
        md = n["body"].strip()
        md = re.sub(r"\A# .*\n+", "", md, count=1)
        md = convert_wikilinks(md)
        payload[n["slug"]] = {
            "title": n["title"], "group": n["group"],
            "groupLabel": GROUPS[n["group"]]["label"],
            "color": GROUPS[n["group"]]["color"],
            "rel": n["rel"], "degree": deg[n["slug"]],
            "out": [{"id": s, "title": by[s]["title"]} for s in n["out"] if s in by],
            "inn": [{"id": s, "title": by[s]["title"]} for s in n["inn"] if s in by],
            "md": md,
        }
    (HERE / "assets" / "notes-data.js").write_text(
        "window.RATTLE_NOTES = " + js_json(payload) + ";\n", encoding="utf-8")
    return graph, payload


def header(active: str, root: str = "") -> str:
    def items():
        return "".join(
            f'<a href="{root}{fn}"' + (' aria-current="page"' if key == active else '') + f'>{label}</a>'
            for fn, key, label in NAV)
    return f'''<header class="topbar" id="topbar">
  <div class="topbar-inner">
    <a class="brand" href="{root}index.html" aria-label="RATTLE ARCH, на главную"><span class="brand-mark" aria-hidden="true">◈</span><span class="brand-name">RATTLE ARCH</span><span class="brand-badge">RESEARCH PREVIEW</span></a>
    <nav class="topnav" aria-label="Основная навигация">{items()}<a class="topbar-repo" href="{REPO}" target="_blank" rel="noopener">GitHub ↗</a></nav>
    <details class="topbar-mobile"><summary>Меню</summary><div class="topbar-mobile-links">{items()}<a href="{REPO}" target="_blank" rel="noopener">GitHub ↗</a></div></details>
  </div>
</header>'''


def footer(root: str = "") -> str:
    return f'''<footer class="site-footer">
  <div class="wrap">
    <div class="footer-inner"><div class="footer-brand">RATTLE ARCH · EVIDENCE-FIRST</div><div class="footer-copy"><a href="{REPO}" target="_blank" rel="noopener">github.com/yunusovt983-art/rattle_arch</a> · <a href="{WIKI_REPO}" target="_blank" rel="noopener">вики-источник</a> · <a href="{root}index.html#top">наверх ↑</a></div></div>
    <p class="footer-fine">Rattle (research preview, снимок 2026-12-17) · 40 заметок · 32 Mermaid-диаграммы · 200 проверенных цитат · 0 ошибок валидации. Статический разбор: сборка и тесты не запускались.</p>
  </div>
</footer>'''


def page_head(title: str, desc: str, path: str = "", *, root: str = "",
              schema: str = "", noindex: bool = False,
              image_alt: str = IMAGE_ALT, og_type: str = "website") -> str:
    canonical = SITE + path
    robots = '<meta name="robots" content="noindex, follow">\n' if noindex else ''
    return f'''<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(desc)}">
{robots}<meta name="theme-color" content="#f8f4eb">
<meta property="og:site_name" content="RATTLE ARCH">
<meta property="og:locale" content="ru_RU">
<meta property="og:type" content="{og_type}">
<meta property="og:title" content="{html.escape(title)}">
<meta property="og:description" content="{html.escape(desc)}">
<meta property="og:url" content="{canonical}">
<meta property="og:image" content="{SITE}og.jpg">
<meta property="og:image:secure_url" content="{SITE}og.jpg">
<meta property="og:image:type" content="image/jpeg">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{html.escape(image_alt)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{html.escape(title)}">
<meta name="twitter:description" content="{html.escape(desc)}">
<meta name="twitter:image" content="{SITE}og.jpg">
<meta name="twitter:image:alt" content="{html.escape(image_alt)}">
<link rel="canonical" href="{canonical}">
<link rel="sitemap" type="application/xml" href="{SITE}sitemap.xml">
<link rel="icon" href="{root}{vurl('favicon.svg')}" type="image/svg+xml">
<link rel="stylesheet" href="{root}{vurl('assets/site.css')}">
<link rel="stylesheet" href="{root}{vurl('assets/theme-light.css')}">
{schema}
</head>'''


PAGE_META = {
    "index.html": {
        "template": "page_index.html", "nav": "index",
        "title": "Rattle — Архитектура",
        "desc": "Rattle research preview: контракты AnTT, формальная семантика MIR, verified backend до x86-64 Linux и Lean/AnTT модель x86 — 40 заметок, AST и LSP.",
    },
    "architecture.html": {
        "template": "page_architecture.html", "nav": "architecture",
        "title": "Контур — Архитектура Rattle",
        "desc": "Контур доверия Rattle: три артефакта, frontend → MIR → AnTT → verified backend → x86-model, bootstrap и trusted base.",
    },
    "navigation.html": {
        "template": "page_navigation.html", "nav": "navigation",
        "title": "Навигация: AST и LSP — Архитектура Rattle",
        "desc": "AST-разрез Rattle: tree-sitter для .antt и .rs, структурный сканер .rt, query-движок Session и проект rattle lsp.",
    },
    "evidence.html": {
        "template": "page_evidence.html", "nav": "evidence",
        "title": "Границы и источники — Архитектура Rattle",
        "desc": "Проверка утверждений Rattle: 10× и <100 мс — цели, компилятор на Rattle, 1,5× zlib — preliminary, parser ≡ spec, а не intent.",
    },
    "atlas.html": {
        "template": "page_atlas.html", "nav": "atlas",
        "title": "Атлас заметок — Архитектура Rattle",
        "desc": "40 заметок об архитектуре Rattle: категории, поиск, полный текст заметок с Mermaid-диаграммами и source-цитатами.",
    },
    "note.html": {
        "template": "page_note.html", "nav": "atlas",
        "title": "Заметка — Архитектура Rattle",
        "desc": "Чтение заметки из архитектурной вики Rattle.",
        "noindex": True,
    },
}
ARTICLE_SECTION = {
    "architecture.html": "Архитектура",
    "navigation.html": "Навигация",
    "evidence.html": "Границы и источники",
}


def write_sitemap(paths):
    urls = "\n".join(
        f"  <url><loc>{html.escape(site_url(p))}</loc><lastmod>{LASTMOD}</lastmod></url>"
        for p in paths
    )
    (HERE / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + urls + '\n</urlset>\n', encoding="utf-8")


def main():
    global WIKI, LOOKUP
    ap = argparse.ArgumentParser()
    ap.add_argument("--wiki", default=str(DEFAULT_WIKI))
    args = ap.parse_args()
    WIKI = Path(args.wiki).resolve()
    LOOKUP = {}
    UNRESOLVED.clear()

    notes = load_notes()
    by_slug, edges, deg = make_notes(notes)
    graph, payload = write_data(notes, edges, deg)

    stats = json.loads((WIKI / ".workflow/rattle-architecture/note-stats.json").read_text())
    diagrams = sum(x.get("diagrams", 0) for x in stats)
    citations = sum(x.get("citations", 0) for x in stats)
    words = sum(x.get("words", 0) for x in stats)
    wlinks = sum(x.get("wikilinks", 0) for x in stats)

    repl = {
        "{{GRAPH_NODES}}": str(len(notes)),
        "{{GRAPH_LINKS}}": str(len(edges)),
        "{{DIAGRAMS}}": str(diagrams),
        "{{CITATIONS}}": str(citations),
        "{{WORDS}}": f"{words:,}".replace(",", " "),
        "{{WLINKS}}": str(wlinks),
    }

    by_group = {key: [] for key in GROUP_ORDER}
    for n in notes:
        by_group.setdefault(n["group"], []).append(n)
    for xs in by_group.values():
        xs.sort(key=lambda n: (-deg.get(n["slug"], 0), n["title"].lower()))
    categories = [k for k in GROUP_ORDER if by_group.get(k)]

    cat_entries = [(GROUPS[k]["label"], site_url(category_url(k))) for k in categories]
    cat_list = item_list_node(SITE + "atlas.html#categories", "Категории атласа", cat_entries)
    cat_cards = "\n".join(category_card(k, len(by_group.get(k, []))) for k in categories)
    all_entries = [(n["title"], site_url(note_url(n["slug"])))
                   for k in categories for n in by_group[k]]
    all_list = item_list_node(SITE + "atlas.html#note-list", "Все заметки RATTLE ARCH", all_entries)

    canonical_paths = []

    for filename in PAGES:
        meta = PAGE_META[filename]
        body = (HERE / "src" / meta["template"]).read_text(encoding="utf-8").strip()
        for key, value in repl.items():
            body = body.replace(key, value)
        if filename == "atlas.html":
            body = body.replace("{{CATEGORY_CARDS}}", cat_cards)

        extra = ""
        if filename == "index.html":
            extra = (f'<script src="{vurl("assets/graph-data.js")}" defer></script>'
                     f'<script src="{vurl("assets/graph.js")}" defer></script>')
        elif filename == "atlas.html":
            extra = (f'<script src="{vurl("assets/notes-data.js")}" defer></script>'
                     f'<script src="{vurl("assets/atlas.js")}" defer></script>')
        elif filename == "note.html":
            extra = (f'<script src="{vurl("assets/notes-data.js")}" defer></script>'
                     f'<script src="{vurl("assets/note.js")}" defer></script>')

        path = "" if filename == "index.html" else filename
        url = site_url(path)
        crumbs = None
        if filename not in ("index.html", "note.html"):
            crumbs = [("RATTLE ARCH", SITE), (PAGE_LABEL[filename], url)]

        if filename == "atlas.html":
            schema = jsonld_graph(url, meta["title"], meta["desc"], "CollectionPage",
                                  crumbs, cat_list["@id"], [cat_list, all_list])
            og_type = "website"
        elif filename == "note.html":
            schema = jsonld_graph(url, meta["title"], meta["desc"], "WebPage")
            og_type = "website"
        else:
            section = ARTICLE_SECTION.get(filename)
            schema = jsonld_graph(url, meta["title"], meta["desc"], "WebPage",
                                  crumbs, article_section=section)
            og_type = "article" if section else "website"

        head = page_head(meta["title"], meta["desc"], path, schema=schema,
                         noindex=meta.get("noindex", False), og_type=og_type)
        doc = head + f'''
<body class="page page--{meta["nav"]}">
<a class="skip" href="#main">К содержанию</a>
{header(meta["nav"])}
<main id="main">
{body}
</main>
{footer()}
<script src="{vurl('assets/app.js')}" defer></script>
{extra}
</body>
</html>
'''
        (HERE / filename).write_text(doc, encoding="utf-8")
        if not meta.get("noindex"):
            canonical_paths.append(path)

    # ---------- category landing pages ----------
    for key in categories:
        xs = by_group[key]
        n = len(xs)
        seo = CATEGORY_SEO[key]
        path = category_url(key)
        url = site_url(path)
        label = GROUPS[key]["label"]
        card_html = "\n".join(note_card(x, deg.get(x["slug"], 0), "../../") for x in xs)
        other_links = "".join(
            f'<a href="../../{category_url(k)}">{html.escape(GROUPS[k]["label"])} '
            f'<small>{len(by_group[k])}</small></a>'
            for k in categories if k != key)
        body = (HERE / "src" / "page_category.html").read_text(encoding="utf-8")
        body = (body.replace("{{LABEL}}", html.escape(label))
                    .replace("{{H1}}", html.escape(seo["h1"]))
                    .replace("{{DESC}}", html.escape(seo["desc"]))
                    .replace("{{COUNT}}", str(n))
                    .replace("{{COUNT_WORD}}", plural_notes(n))
                    .replace("{{COUNT_PHRASE}}", f"{n} {plural_notes(n)}")
                    .replace("{{CARDS}}", card_html)
                    .replace("{{CAT_NAV}}", other_links))
        entries = [(x["title"], site_url(note_url(x["slug"]))) for x in xs]
        lst = item_list_node(url + "#note-list", f"Заметки категории «{label}»", entries)
        crumbs = [("RATTLE ARCH", SITE), ("Атлас", site_url("atlas.html")), (label, url)]
        schema = jsonld_graph(url, seo["title"], seo["desc"], "CollectionPage",
                              crumbs, lst["@id"], [lst])
        doc = page_head(seo["title"], seo["desc"], path, root="../../", schema=schema) + f'''
<body class="page page--atlas">
<a class="skip" href="#main">К содержанию</a>
{header("atlas", "../../")}
<main id="main">
{body}
</main>
{footer("../../")}
<script src="../../{vurl('assets/app.js')}" defer></script>
</body>
</html>
'''
        out = HERE / "categories" / CATEGORY_SLUGS[key] / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(doc, encoding="utf-8")
        canonical_paths.append(path)

    # ---------- static note pages (unique URLs and metadata) ----------
    for n in notes:
        slug = n["slug"]
        path = note_url(slug)
        url = site_url(path)
        title = f"{n['title']} — Архитектура Rattle"
        desc = note_description(n, deg.get(slug, 0))
        cat_label = GROUPS[n["group"]]["label"]
        crumbs = [("RATTLE ARCH", SITE), ("Атлас", site_url("atlas.html")),
                  (cat_label, site_url(category_url(n["group"]))), (n["title"], url)]
        schema = jsonld_graph(url, title, desc, "WebPage", crumbs,
                              article_section=cat_label)
        extra = (f'<script>window.RATTLE_NOTE_ID={js_string(slug)};</script>'
                 f'<script src="{vurl("assets/notes-data.js")}" defer></script>'
                 f'<script src="{vurl("assets/note.js")}" defer></script>')
        body = note_page_body(n, deg.get(slug, 0))
        doc = page_head(title, desc, path, schema=schema,
                        image_alt=f"RATTLE ARCH — {n['title']}", og_type="article") + f'''
<body class="page page--atlas">
<a class="skip" href="#main">К содержанию</a>
{header("atlas")}
<main id="main">
{body}
</main>
{footer()}
<script src="{vurl('assets/app.js')}" defer></script>
{extra}
</body>
</html>
'''
        (HERE / path).write_text(doc, encoding="utf-8")
        canonical_paths.append(path)

    write_sitemap(canonical_paths)
    print("notes", len(notes), "edges", len(edges), "groups", Counter(n["group"] for n in notes))
    print("diagrams", diagrams, "citations", citations, "words", words, "wlinks", wlinks)
    print("unresolved", len(UNRESOLVED), Counter(x[0] for x in UNRESOLVED).most_common(10))
    print("pages", len(canonical_paths) + 1, "sitemap", len(canonical_paths))


if __name__ == "__main__":
    main()
