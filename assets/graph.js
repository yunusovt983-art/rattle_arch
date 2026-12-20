(() => {
  const cv = document.getElementById('heroGraph');
  const data = window.RATTLE_GRAPH;
  if (!cv || !data) return;
  const ctx = cv.getContext('2d');
  const legend = document.getElementById('graphLegend');
  const status = document.getElementById('graphStatus');
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const byKey = Object.fromEntries(data.groups.map(g => [g.k, g]));
  const nodes = data.nodes.map((n, i) => Object.assign({}, n, {i, x: 0, y: 0, z: 0}));
  const idx = new Map(nodes.map(n => [n.id, n]));
  const links = data.links.map(([a, b]) => ({a: idx.get(a), b: idx.get(b)})).filter(l => l.a && l.b);
  const hidden = new Set();
  const maxDeg = Math.max(1, ...nodes.map(n => n.d || 0));
  nodes.forEach((n, i) => {
    const k = i + 0.5, phi = 2.399963229728653;
    const y = 1 - 2 * k / nodes.length;
    const rr = Math.sqrt(Math.max(0, 1 - y * y));
    const radius = 0.70 + 0.30 * (1 - Math.sqrt((n.d || 0) / maxDeg));
    n.x = Math.cos(phi * i) * rr * radius;
    n.y = y * radius;
    n.z = Math.sin(phi * i) * rr * radius;
  });
  let W = 0, H = 0, dpr = 1, rotX = -0.22, rotY = 0.42, hover = null, drag = null, dragged = false;
  let screen = [];

  function resize() {
    const r = cv.getBoundingClientRect();
    if (!r.width || !r.height) return;
    dpr = Math.min(devicePixelRatio || 1, 2);
    W = r.width; H = r.height;
    cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr);
    draw();
  }

  function project(n) {
    const cy = Math.cos(rotY), sy = Math.sin(rotY);
    const x1 = n.x * cy - n.z * sy;
    const z1 = n.x * sy + n.z * cy;
    const cx = Math.cos(rotX), sx = Math.sin(rotX);
    const y1 = n.y * cx - z1 * sx;
    const z2 = n.y * sx + z1 * cx;
    const wide = W > 900;
    const cxpx = W * 0.50;
    const cypx = H * 0.50;
    const s = Math.min(W, H) * (wide ? 0.52 : 0.42) / (1 + z2 * 0.26);
    return {x: cxpx + x1 * s, y: cypx + y1 * s, z: z2, s};
  }

  function colors(g) { return (byKey[g] || {color: '#0a788a'}).color; }

  function draw() {
    if (!W || !H) return;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, W, H);
    screen = nodes.map((n, i) => Object.assign({n, i}, project(n)));
    for (const l of links) {
      if (hidden.has(l.a.g) || hidden.has(l.b.g)) continue;
      const a = screen[l.a.i], b = screen[l.b.i];
      const alpha = 0.07 + Math.max(0, 1 - (a.z + b.z + 2) / 4) * 0.25;
      ctx.strokeStyle = `rgba(25,103,118,${alpha.toFixed(3)})`;
      ctx.lineWidth = 0.8;
      ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke();
    }
    for (const s of [...screen].sort((a, b) => a.z - b.z)) {
      const n = s.n;
      if (hidden.has(n.g)) continue;
      const isHover = hover === n.i;
      const r = Math.max(1.6, (2.0 + Math.sqrt(n.d || 0) * 1.06) * (0.82 + (1 - s.z) * 0.11));
      const c = colors(n.g);
      ctx.beginPath(); ctx.arc(s.x, s.y, r * 2.6, 0, Math.PI * 2);
      ctx.fillStyle = c; ctx.globalAlpha = isHover ? 0.20 : 0.075; ctx.fill();
      ctx.beginPath(); ctx.arc(s.x, s.y, isHover ? r + 1.4 : r, 0, Math.PI * 2);
      ctx.fillStyle = c; ctx.globalAlpha = isHover ? 1 : 0.94; ctx.fill();
      ctx.globalAlpha = 1;
      ctx.lineWidth = 1.15; ctx.strokeStyle = 'rgba(255,253,248,.92)'; ctx.stroke();
      if (isHover) {
        ctx.beginPath(); ctx.arc(s.x, s.y, r + 5.6, 0, Math.PI * 2);
        ctx.lineWidth = 1.4; ctx.strokeStyle = 'rgba(10,120,138,.55)'; ctx.stroke();
      }
    }
    // A sparse label layer: top hubs always, hovered note in full.
    const labels = nodes.filter(n => (n.d || 0) >= 12 || hover === n.i).slice(0, 16);
    ctx.font = '11px ui-monospace, SFMono-Regular, Menlo, monospace';
    ctx.textBaseline = 'middle';
    for (const n of labels) {
      const s = screen[n.i];
      if (!s || hidden.has(n.g)) continue;
      const on = hover === n.i;
      const label = n.t.length > 30 ? n.t.slice(0, 28) + '…' : n.t;
      const x = Math.min(W - 140, Math.max(14, s.x + 11));
      const y = Math.max(20, Math.min(H - 18, s.y - 10));
      const w = ctx.measureText(label).width;
      if (on) {
        ctx.fillStyle = 'rgba(255,253,248,.94)';
        ctx.fillRect(x - 6, y - 11, w + 16, 22);
        ctx.strokeStyle = 'rgba(10,120,138,.48)';
        ctx.strokeRect(x - 6, y - 11, w + 16, 22);
      }
      if (!on) {
        ctx.lineWidth = 3; ctx.strokeStyle = 'rgba(248,244,235,.88)'; ctx.strokeText(label, x, y);
      }
      ctx.fillStyle = on ? '#173038' : 'rgba(36,69,80,.86)';
      ctx.fillText(label, x, y);
    }
  }

  function visibleCount() {
    return {nodes: nodes.filter(n => !hidden.has(n.g)).length,
            links: links.filter(l => !hidden.has(l.a.g) && !hidden.has(l.b.g)).length};
  }

  function refreshStatus() {
    if (!status) return;
    const v = visibleCount();
    status.textContent = `${v.nodes} узлов · ${v.links} связей · wikilinks, не Cargo-граф`;
  }

  if (legend) {
    legend.innerHTML = data.groups.map(g => `<button type="button" class="legend-btn" data-k="${g.k}" aria-pressed="true"><i style="background:${g.color}"></i>${g.label}<span>${g.count}</span></button>`).join('');
    legend.addEventListener('click', e => {
      const b = e.target.closest('button[data-k]'); if (!b) return;
      if (hidden.has(b.dataset.k)) hidden.delete(b.dataset.k); else hidden.add(b.dataset.k);
      b.setAttribute('aria-pressed', String(!hidden.has(b.dataset.k)));
      b.classList.toggle('off', hidden.has(b.dataset.k));
      refreshStatus(); draw();
    });
  }
  refreshStatus();

  function localPoint(e) {
    const r = cv.getBoundingClientRect();
    return {x: e.clientX - r.left, y: e.clientY - r.top, inside: e.clientX >= r.left && e.clientX <= r.right && e.clientY >= r.top && e.clientY <= r.bottom};
  }
  function nearest(x, y) {
    let best = null, bd = 24 * 24;
    for (const s of screen) {
      if (hidden.has(s.n.g)) continue;
      const d = (s.x - x) ** 2 + (s.y - y) ** 2;
      if (d < bd) { bd = d; best = s; }
    }
    return best;
  }
  addEventListener('pointermove', e => {
    const p = localPoint(e);
    if (!p.inside || e.target.closest('a,button,input,summary')) { hover = null; return; }
    if (drag) {
      rotY += (e.clientX - drag.x) * 0.006;
      rotX = Math.max(-1.15, Math.min(1.15, rotX - (e.clientY - drag.y) * 0.004));
      if (Math.abs(e.clientX - drag.x) + Math.abs(e.clientY - drag.y) > 5) dragged = true;
      drag.x = e.clientX; drag.y = e.clientY; draw(); return;
    }
    const n = nearest(p.x, p.y);
    hover = n ? n.i : null;
    cv.style.cursor = n ? 'pointer' : 'grab';
  });
  addEventListener('pointerdown', e => {
    const p = localPoint(e);
    if (!p.inside || e.target.closest('a,button,input,summary')) return;
    drag = {x: e.clientX, y: e.clientY}; dragged = false; hover = null;
  });
  addEventListener('pointerup', e => {
    if (!drag) return;
    if (!dragged) {
      const p = localPoint(e);
      const h = nearest(p.x, p.y);
      if (h) location.href = 'atlas.html?focus=' + encodeURIComponent(h.n.id);
    }
    drag = null;
  });
  addEventListener('resize', resize);
  new ResizeObserver(resize).observe(cv);

  let last = performance.now();
  function tick(t) {
    const dt = Math.min(50, t - last); last = t;
    if (!drag && hover === null && !reduce) rotY += dt * 0.00012;
    draw();
    requestAnimationFrame(tick);
  }
  resize();
  if (reduce) { draw(); } else requestAnimationFrame(tick);
})();
