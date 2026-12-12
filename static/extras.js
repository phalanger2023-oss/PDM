// Mode présentation plein écran (L) et sommaire du PDF (O).
(function () {
  "use strict";
  const $x = (id) => document.getElementById(id);
  const typingIn = (t) => t && (t.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName));

  // ---------- Présentation ----------
  let pres = null; // { zoom }
  async function startPresent() {
    if (pres || !pdfDoc || document.body.dataset.view !== "doc") return;
    pres = { zoom: SCALE, page: curPage };
    if (typeof setMode === "function") setMode("select");
    if (typeof select === "function") select(null);
    document.body.classList.add("presenting");
    try { await document.documentElement.requestFullscreen?.(); } catch (e) {}
    await new Promise((r) => setTimeout(r, 120));
    try {
      const p = await pdfDoc.getPage(clamp(pres.page, 1, pdfDoc.numPages)), vp = p.getViewport({ scale: 1 });
      await setZoom(clamp(Math.min(window.innerWidth / vp.width, window.innerHeight / vp.height) * 0.97, 0.3, 6));
    } catch (e) {}
    goToPage(pres.page);
  }
  async function stopPresent() {
    if (!pres) return;
    const z = pres.zoom, pg = curPage; pres = null;
    document.body.classList.remove("presenting");
    if (document.fullscreenElement) try { await document.exitFullscreen(); } catch (e) {}
    try { await setZoom(z); } catch (e) {}
    if (typeof setTopbarH === "function") setTopbarH();
    goToPage(pg);
  }
  const step = (d) => goToPage(clamp(curPage + d, 1, pages.length));
  document.addEventListener("fullscreenchange", () => { if (pres && !document.fullscreenElement) stopPresent(); });
  document.addEventListener("keydown", (e) => {
    if (!pres) return;
    const k = e.key;
    if (k === "Escape") { e.preventDefault(); e.stopPropagation(); stopPresent(); return; }
    const next = ["ArrowRight", "ArrowDown", "PageDown", " ", "Enter"].includes(k), prev = ["ArrowLeft", "ArrowUp", "PageUp", "Backspace"].includes(k);
    if (next || prev) { e.preventDefault(); e.stopPropagation(); step(next ? 1 : -1); }
    else if (k === "Home") { e.preventDefault(); e.stopPropagation(); goToPage(1); }
    else if (k === "End") { e.preventDefault(); e.stopPropagation(); goToPage(pages.length); }
    else if (k.toLowerCase() === "l" && !e.ctrlKey) { e.preventDefault(); e.stopPropagation(); stopPresent(); }
    else if (!e.ctrlKey && !e.metaKey && k.length === 1) { e.preventDefault(); e.stopPropagation(); } // pas d'édition pendant la présentation
  }, true);
  document.addEventListener("click", (e) => {
    if (!pres) return;
    e.preventDefault(); e.stopPropagation();
    step(e.clientX < window.innerWidth * 0.3 ? -1 : 1);
  }, true);
  window.startPresent = startPresent; window.stopPresent = stopPresent;

  // ---------- Sommaire ----------
  let pop = null;
  function closeToc() { if (pop) { pop.remove(); pop = null; document.removeEventListener("mousedown", outside, true); } }
  function outside(e) { if (pop && !pop.contains(e.target)) closeToc(); }
  async function openToc() {
    if (pop) return closeToc();
    if (!pdfDoc || document.body.dataset.view !== "doc") return;
    pop = document.createElement("div"); pop.id = "tocPop"; pop.setAttribute("role", "dialog"); pop.setAttribute("aria-label", "Sommaire");
    pop.innerHTML = '<div class="toc-head"><b>Sommaire</b><button type="button" class="toc-x" aria-label="Fermer">✕</button></div><div class="toc-body"><p class="toc-empty">Chargement…</p></div>';
    document.body.appendChild(pop);
    pop.querySelector(".toc-x").addEventListener("click", closeToc);
    document.addEventListener("mousedown", outside, true);
    const body = pop.querySelector(".toc-body");
    let toc = [];
    try { const r = await fetch("/api/docs/" + encodeURIComponent(docName) + "/toc"); if (r.ok) toc = (await r.json()).toc || []; } catch (e) {}
    if (!pop) return;
    body.textContent = "";
    if (!toc.length) { const p = document.createElement("p"); p.className = "toc-empty"; p.textContent = "Ce PDF n’a pas de sommaire."; body.appendChild(p); return; }
    const base = Math.min(...toc.map((t) => t.level));
    for (const t of toc) {
      const b = document.createElement("button"); b.type = "button"; b.className = "toc-item";
      b.style.paddingLeft = 10 + (t.level - base) * 16 + "px";
      const s = document.createElement("span"); s.textContent = t.title; const n = document.createElement("em"); n.textContent = typeof pageLabel === "function" ? pageLabel(t.page) : t.page;
      b.append(s, n); b.addEventListener("click", () => { goToPage(t.page); closeToc(); });
      body.appendChild(b);
    }
  }
  window.openToc = openToc;

  document.addEventListener("keydown", (e) => {
    if (e.ctrlKey || e.metaKey || e.altKey || e.isComposing || typingIn(e.target) || pres || document.querySelector(".dlg-back")) return;
    const k = e.key.toLowerCase();
    if (k === "l") { e.preventDefault(); startPresent(); }
    else if (k === "o") { e.preventDefault(); openToc(); }
    else if (k === "escape") closeToc();
  });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && pop) closeToc(); }, true);
})();

// ---- Légende des icônes : construite à partir des vrais boutons (jamais désynchronisée) et affichée dans l'aide ----
(function () {
  "use strict";
  const SRC = ".toolbar .tool[title], .toolbar .seg[title], #thumbs .thumbtools .tbtn[title], #thumbs .thumbtools button[title], #optsPanel .tool[title]";
  const short = (t) => String(t).split(/\s*[:(–—]\s*/)[0].trim();
  function build() {
    const help = document.getElementById("help"); if (!help) return;
    let dl = help.querySelector("dl.legend"); if (dl) dl.remove();
    dl = document.createElement("dl"); dl.className = "keys legend";
    const head = document.createElement("dt"); head.className = "keyhead"; head.textContent = "Légende des icônes"; dl.appendChild(head);
    const seen = new Set();
    for (const el of document.querySelectorAll(SRC)) {
      const use = el.querySelector("svg use"), title = el.getAttribute("title"); if (!use || !title || seen.has(title)) continue;
      seen.add(title);
      const dt = document.createElement("dt"), svg = document.createElementNS("http://www.w3.org/2000/svg", "svg"), u = document.createElementNS("http://www.w3.org/2000/svg", "use");
      svg.setAttribute("class", "ic"); u.setAttribute("href", use.getAttribute("href")); svg.appendChild(u);
      const nm = document.createElement("span"); nm.textContent = " " + short(el.getAttribute("aria-label") || title);
      dt.append(svg, nm);
      const dd = document.createElement("dd"); dd.textContent = title;
      dl.append(dt, dd);
    }
    help.appendChild(dl);
  }
  document.getElementById("helpBtn")?.addEventListener("click", () => setTimeout(build, 0));
  window.buildIconLegend = build;
})();
