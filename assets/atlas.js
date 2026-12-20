(() => {
  const N = window.RATTLE_NOTES;
  const grid = document.getElementById('atlasGrid');
  if (!N || !grid) return;
  const search = document.getElementById('atlasSearch');
  const filters = document.getElementById('atlasFilters');
  const meta = document.getElementById('atlasMeta');
  const empty = document.getElementById('atlasEmpty');
  const order = ['architecture', 'deep', 'concept', 'index', 'research'];
  const labels = Object.fromEntries(Object.entries(N).map(([id, n]) => [n.group, n.groupLabel]));
  const color = Object.fromEntries(Object.entries(N).map(([id, n]) => [n.group, n.color]));
  const ents = Object.entries(N).map(([id, n]) => ({id, ...n}));
  let active = 'all', q = '';
  const urlQ = new URLSearchParams(location.search).get('q');
  if (urlQ) { q = urlQ; search.value = urlQ; }
  ents.sort((a, b) => order.indexOf(a.group) - order.indexOf(b.group) || b.degree - a.degree || a.title.localeCompare(b.title, 'ru'));
  const counts = {};
  for (const e of ents) counts[e.group] = (counts[e.group] || 0) + 1;

  filters.innerHTML = `<button type="button" class="filter-btn is-on" data-g="all">Все · ${ents.length}</button>` +
    order.filter(g => counts[g]).map(g => `<button type="button" class="filter-btn" data-g="${g}">${labels[g]} · ${counts[g]}</button>`).join('');

  const card = e => `<a class="atlas-card" id="card-${e.id}" data-group="${e.group}" href="note-${encodeURIComponent(e.id)}.html">
    <span class="ac-group" style="--gc:${e.color}">${e.groupLabel} <i></i></span>
    <h3>${esc(e.title)} <span class="ac-arrow">→</span></h3>
    <p>${e.degree ? e.degree + ' связей · ' : ''}${esc(e.rel)}</p></a>`;
  const esc = s => String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

  function render() {
    const ql = q.trim().toLowerCase();
    const xs = ents.filter(e => (active === 'all' || e.group === active) && (!ql || (e.title + ' ' + e.rel + ' ' + e.groupLabel + ' ' + e.md).toLowerCase().includes(ql)));
    grid.innerHTML = xs.map(card).join('');
    meta.textContent = `Показано ${xs.length} из ${ents.length} · нажмите заметку, чтобы читать её целиком`;
    empty.style.display = xs.length ? 'none' : 'block';
  }
  search.addEventListener('input', () => { q = search.value; render(); });
  filters.addEventListener('click', e => {
    const b = e.target.closest('[data-g]'); if (!b) return;
    active = b.dataset.g;
    filters.querySelectorAll('.filter-btn').forEach(x => x.classList.toggle('is-on', x === b));
    render();
  });
  addEventListener('keydown', e => {
    if (e.key === '/' && !/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName)) { e.preventDefault(); search.focus(); }
    if (e.key === 'Escape' && document.activeElement === search) { search.value = ''; q = ''; render(); search.blur(); }
  });
  render();

  const focus = new URLSearchParams(location.search).get('focus');
  if (focus) {
    const el = document.getElementById('card-' + focus);
    if (el) { el.scrollIntoView({block: 'center'}); el.classList.add('focus'); }
  }
})();
