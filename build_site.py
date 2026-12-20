#!/usr/bin/env python3
"""Build the static Rattle Architecture site from Language/rattle/wiki.

No third-party Python dependencies.  Run from this directory:

    python3 build_site.py [--wiki PATH]

The generated HTML, JS data and static assets are what GitHub Pages serves.
"""
from __future__ import annotations

import argparse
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
            return f"[{label}](note.html?id={urllib.parse.quote(dst, safe='')})"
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


def header(active: str) -> str:
    links = [
        ("index.html", "index", "Обзор"),
        ("architecture.html", "architecture", "Контур"),
        ("navigation.html", "navigation", "Навигация"),
        ("evidence.html", "evidence", "Границы"),
        ("atlas.html", "atlas", "Атлас"),
    ]
    def items():
        return "".join(
            f'<a href="{fn}"' + (' aria-current="page"' if key == active else '') + f'>{label}</a>'
            for fn, key, label in links)
    return f'''<header class="topbar" id="topbar">
  <div class="topbar-inner">
    <a class="brand" href="index.html" aria-label="RATTLE ARCH, на главную"><span class="brand-mark" aria-hidden="true">◈</span><span class="brand-name">RATTLE ARCH</span><span class="brand-badge">RESEARCH PREVIEW</span></a>
    <nav class="topnav" aria-label="Основная навигация">{items()}<a class="topbar-repo" href="{REPO}" target="_blank" rel="noopener">GitHub ↗</a></nav>
    <details class="topbar-mobile"><summary>Меню</summary><div class="topbar-mobile-links">{items()}<a href="{REPO}" target="_blank" rel="noopener">GitHub ↗</a></div></details>
  </div>
</header>'''


def footer() -> str:
    return f'''<footer class="site-footer">
  <div class="wrap">
    <div class="footer-inner"><div class="footer-brand">RATTLE ARCH · EVIDENCE-FIRST</div><div class="footer-copy"><a href="{REPO}" target="_blank" rel="noopener">github.com/yunusovt983-art/rattle_arch</a> · <a href="{WIKI_REPO}" target="_blank" rel="noopener">вики-источник</a> · <a href="index.html#top">наверх ↑</a></div></div>
    <p class="footer-fine">Rattle (research preview, снимок 2026-12-17) · 40 заметок · 32 Mermaid-диаграммы · 200 проверенных цитат · 0 ошибок валидации. Статический разбор: сборка и тесты не запускались.</p>
  </div>
</footer>'''


def page_head(title: str, desc: str, path: str = "") -> str:
    canonical = SITE + path
    return f'''<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(desc)}">
<meta name="theme-color" content="#f8f4eb">
<meta property="og:title" content="{html.escape(title)}">
<meta property="og:description" content="{html.escape(desc)}">
<meta property="og:type" content="website">
<meta property="og:url" content="{canonical}">
<meta property="og:image" content="{SITE}og.jpg">
<meta name="twitter:card" content="summary_large_image">
<link rel="canonical" href="{canonical}">
<link rel="icon" href="favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="assets/site.css">
<link rel="stylesheet" href="assets/theme-light.css">
{{extra}}
</head>'''

PAGE_META = {
    "index.html": {
        "template": "page_index.html", "nav": "index",
        "title": "Rattle — Архитектура",
        "desc": "Rattle research preview: контракты AnTT, формальная семантика MIR, verified backend до x86-64 Linux и Lean/AnTT модель x86 — 40 заметок, AST-разрез и карта доверия.",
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
        "desc": "40 заметок об архитектуре Rattle: поиск, разделы, полный текст заметок с Mermaid-диаграммами и source-цитатами.",
    },
    "note.html": {
        "template": "page_note.html", "nav": "atlas",
        "title": "Заметка — Архитектура Rattle",
        "desc": "Чтение заметки из архитектурной вики Rattle.",
    },
}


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

    for filename in PAGES:
        meta = PAGE_META[filename]
        body = (HERE / "src" / meta["template"]).read_text(encoding="utf-8").strip()
        for key, value in repl.items():
            body = body.replace(key, value)
        extra = ""
        if filename == "index.html":
            extra = '<script src="assets/graph-data.js" defer></script><script src="assets/graph.js" defer></script>'
        elif filename == "atlas.html":
            extra = '<script src="assets/notes-data.js" defer></script><script src="assets/atlas.js" defer></script>'
        elif filename == "note.html":
            extra = '<script src="assets/notes-data.js" defer></script><script src="assets/note.js" defer></script>'
        path = "" if filename == "index.html" else filename
        head = page_head(meta["title"], meta["desc"], path).replace("{extra}", "")
        doc = head + f'''
<body class="page page--{meta["nav"]}">
<a class="skip" href="#main">К содержанию</a>
{header(meta["nav"])}
<main id="main">
{body}
</main>
{footer()}
<script src="assets/app.js" defer></script>
{extra}
</body>
</html>
'''
        (HERE / filename).write_text(doc, encoding="utf-8")

    (HERE / "robots.txt").write_text(
        "User-agent: *\nAllow: /\nSitemap: " + SITE + "sitemap.xml\n", encoding="utf-8")
    urls = [SITE if f == "index.html" else SITE + f for f in PAGES if f != "note.html"]
    (HERE / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(f"  <url><loc>{u}</loc></url>" for u in urls)
        + "\n</urlset>\n", encoding="utf-8")

    print("notes", len(notes), "edges", len(edges), "groups", Counter(n["group"] for n in notes))
    print("diagrams", diagrams, "citations", citations, "words", words, "wlinks", wlinks)
    print("unresolved", len(UNRESOLVED), Counter(x[0] for x in UNRESOLVED).most_common(10))


if __name__ == "__main__":
    main()
