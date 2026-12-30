# RATTLE ARCH — сайт об архитектуре Rattle

Статический сайт-исследование **Rattle** (research preview Anthropic): контракты
AnTT, формальная семантика MIR, verified backend до x86-64 Linux и Lean/AnTT
модель машины.

- Live: <https://yunusovt983-art.github.io/rattle_arch/>
- Вики-источник: <https://github.com/yunusovt983-art/rattle>
- Upstream: <https://github.com/anthropics/rattle> (снимок 2026-12-17)

## Страницы

- `index.html` — hero, живой граф 49 заметок и 242 wikilink-связей, три артефакта, числа, линзы, hotspots;
- `architecture.html` — контур доверия: frontend → MIR → AnTT → backend → ELF, bootstrap, TCB и границы;
- `navigation.html` — три AST-линзы: `.antt`, `.rs`, `.rt`; `antt lsp` и проект `rattle lsp`;
- `evidence.html` — матрица заявлений, первоисточник, три бага парсера, что не проверено;
- `atlas.html` — 49 заметок с поиском и фильтром; `note.html` — читалка заметки.

Данные (`assets/graph-data.js`, `assets/notes-data.js`) генерируются `build_site.py`
из отдельной вики [yunusovt983-art/rattle](https://github.com/yunusovt983-art/rattle) (в рабочем дереве — `Language/rattle`). Исходники шаблонов, CSS и JS лежат в `src/`, `assets/`; светлая редакционная тема — `assets/theme-light.css`.

## Локально

```sh
python3 -m http.server 8000
# → http://localhost:8000/index.html
```

Перегенерировать из вики (когда она лежит рядом в рабочем дереве):

```sh
python3 build_site.py --wiki /Volumes/Kingston/Wiki_Language/Language/rattle
```

Сайт не требует сборки для просмотра. Читалка заметок подключает CDN `marked`
и `mermaid`; статические страницы работают без сети. Это статический срез, а
не бенчмарк: сборка и тесты Rattle не запускались. Дефекты в цифрах и
оговорках — в `evidence.html` и в исходных заметках вики.


## SEO-слой

- канонические страницы: 5 основных, 5 категорий (`categories/<slug>/`) и 40 статических заметок (`note-<slug>.html`);
- у каждой — уникальные `title`, description, canonical, Open Graph/Twitter, один JSON-LD `@graph` (WebSite, WebPage/CollectionPage, TechArticle для статей, BreadcrumbList, ItemList);
- `atlas.html?q=` работает как SearchAction; старая читалка `note.html?id=` оставлена с `noindex, follow`;
- `sitemap.xml` содержит только канонические URL; ссылки на статические заметки строит `build_site.py`;
- CSS, JS и favicon версионируются content-hash (`?v=`).
