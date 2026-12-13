// Notes de version : fenêtre ouverte depuis l'accueil. Le contenu vient de /api/releases (releases.py).
(() => {
  const dlg = document.getElementById("relDlg"), btn = document.getElementById("relBtn"), body = document.getElementById("relBody");
  if (!dlg || !btn) return;
  const SECTIONS = [["nouveautes", "Nouveautés"], ["ameliorations", "Améliorations"], ["corrections", "Corrections"]];
  const fmt = (d) => (d ? new Date(d + "T12:00:00").toLocaleDateString("fr-FR", { dateStyle: "long" }) : "");
  const mk = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text) e.textContent = text; return e; };
  let loaded = false;
  const credits = mk("div", "credits"); credits.hidden = true;
  const cbtn = mk("button", "rel-link", "Crédits"); cbtn.type = "button";
  cbtn.addEventListener("click", async () => {
    if (!credits.hidden) { credits.hidden = true; body.hidden = false; cbtn.textContent = "Crédits"; return; }
    credits.replaceChildren();
    try {
      const c = await (await fetch("/api/credits")).json();
      (c.lines || []).forEach((l) => { const p = mk("p", "credit-line"); if (l.label) p.append(mk("span", "muted", l.label + " ")); p.append(mk("b", "", l.value)); credits.append(p); });
      if (c.quote) { const q = mk("blockquote", "credit-quote", "« " + c.quote + " »"); if (c.quote_author) q.append(mk("footer", "muted", "— " + c.quote_author)); credits.append(q); }
      if (!credits.children.length) credits.append(mk("p", "muted", "Aucun crédit renseigné pour l'instant (à remplir dans DeepWell → Notes de version → Crédits)."));
    } catch { credits.append(mk("p", "muted", "Impossible de charger les crédits.")); }
    credits.hidden = false; body.hidden = true; cbtn.textContent = "← Notes de version";
  });
  body.before(credits); document.getElementById("relClose").before(cbtn);

  const SEEN = "pdm.seenVersion";
  const seen = () => { try { return localStorage.getItem(SEEN); } catch { return null; } };
  const markSeen = (v) => { try { localStorage.setItem(SEEN, v); } catch { /* stockage indisponible : la pastille reste */ } btn.classList.remove("unseen"); };
  let current = null;
  fetch("/api/releases").then((r) => (r.ok ? r.json() : null)).then((d) => {
    if (!d) return;
    current = d.version; btn.textContent = "Notes de version · alpha " + d.version;
    // première visite sur cet appareil : rien à signaler (on ne sait pas ce qui est nouveau pour toi)
    if (seen() === null) { markSeen(d.version); return; }
    if (seen() !== d.version) { btn.classList.add("unseen"); btn.append(mk("span", "rel-dot")); btn.title = "Nouveautés depuis ta dernière visite"; }
  }).catch(() => {});
  let filter = "", list = [], terms = [];
  // Recherche : sans accent ni majuscule, tous les mots saisis doivent être présents dans l'entrée.
  const strip = (t) => String(t).normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  const matches = (text) => { const n = strip(text); return terms.every((t) => n.includes(t)); };
  const highlight = (text) => { // texte avec <mark> sur les mots cherchés, sans innerHTML ; index lettre par lettre pour tolérer les accents
    if (!terms.length) return [document.createTextNode(text)];
    let norm = ""; const map = [], chars = [...text];
    chars.forEach((ch, i) => { const n = strip(ch); for (let k = 0; k < n.length; k++) { norm += n[k]; map.push(i); } });
    const hit = new Array(chars.length).fill(false);
    for (const t of terms) for (let at = norm.indexOf(t); at !== -1; at = norm.indexOf(t, at + 1)) for (let k = at; k < at + t.length; k++) hit[map[k]] = true;
    const out = []; let cur = "", on = false;
    const flush = () => { if (cur) out.push(on ? mk("mark", "", cur) : document.createTextNode(cur)); cur = ""; };
    chars.forEach((ch, i) => { if (hit[i] !== on) { flush(); on = hit[i]; } cur += ch; }); flush();
    return out;
  };
  const search = mk("input", "rel-search"); search.type = "search"; search.placeholder = "Rechercher un mot dans les notes de version…"; search.setAttribute("aria-label", "Rechercher dans les notes de version");
  const info = mk("div", "rel-found");
  const bar = mk("div", "rel-filters"), wrap = mk("div", "rel-list");
  body.append(search, bar, info, wrap);
  search.addEventListener("input", () => { terms = strip(search.value).split(/\s+/).filter(Boolean); draw(); });
  search.addEventListener("keydown", (e) => { if (e.key === "Escape" && search.value) { search.value = ""; terms = []; draw(); e.stopPropagation(); e.preventDefault(); } });

  const draw = () => {
    const seenIdx = list.findIndex((r) => r.version === seen());
    const isNew = (k) => k === 0 || (seenIdx > 0 && k < seenIdx); // dernière version + tout ce qui est plus récent que la dernière visite
    const chips = [["", "Tout"], ...SECTIONS].map(([k, label]) => { const b = mk("button", "rel-chip" + (filter === k ? " on" : ""), label); b.type = "button"; b.addEventListener("click", () => { filter = k; draw(); }); return b; });
    const all = mk("button", "rel-chip", "Tout déplier / replier"); all.type = "button";
    all.addEventListener("click", () => { const ds = [...wrap.querySelectorAll("details.rel")]; const open = ds.some((d) => !d.open); ds.forEach((d) => { d.open = open; }); });
    bar.replaceChildren(...chips, mk("span", "rel-spacer"), all);
    let found = 0;
    const rows = list.map((rel, k) => {
      const headHit = terms.length && matches("Alpha " + rel.version + " " + fmt(rel.date)); // la version ou la date cherchée montre toute l'entrée
      const items = (key) => (rel[key] || []).filter((t) => !terms.length || headHit || matches(t));
      const secs = SECTIONS.filter(([key]) => items(key).length && (!filter || filter === key));
      if (!secs.length) return null;
      found += secs.reduce((n, [key]) => n + items(key).length, 0);
      const det = mk("details", "rel"); det.open = isNew(k) || !!filter || terms.length > 0;
      const sum = mk("summary", "rel-head");
      { const h3 = mk("h3"); h3.append(...highlight("Alpha " + rel.version)); sum.append(h3); }
      if (k === 0) sum.append(mk("span", "rel-tag", "Dernière version"));
      else if (seenIdx > 0 && k < seenIdx) sum.append(mk("span", "rel-tag", "Nouveau"));
      if (rel.date) sum.append(mk("span", "rel-date", fmt(rel.date)));
      sum.append(mk("span", "rel-counts", SECTIONS.filter(([key]) => (rel[key] || []).length).map(([key, label]) => rel[key].length + " " + label.toLowerCase()).join(" · ")));
      det.append(sum);
      for (const [key, label] of secs) {
        const blk = mk("div", "rel-block"); blk.append(mk("h4", "", label));
        const ul = mk("ul"); items(key).forEach((t) => { const li = mk("li"); li.append(...highlight(t)); ul.append(li); }); blk.append(ul); det.append(blk);
      }
      return det;
    }).filter(Boolean);
    info.textContent = terms.length && found ? found + " entrée" + (found > 1 ? "s" : "") + " trouvée" + (found > 1 ? "s" : "") + " dans " + rows.length + " version" + (rows.length > 1 ? "s" : "") : "";
    wrap.replaceChildren(...(rows.length ? rows : [mk("p", "muted", terms.length ? "Aucune entrée ne contient ces mots." : "Aucune entrée de ce type.")]));
  };
  async function load() {
    const r = await fetch("/api/releases");
    if (!r.ok) { wrap.textContent = "Impossible de charger les notes de version."; return; }
    const d = await r.json(); list = d.releases; current = d.version; draw();
  }
  btn.addEventListener("click", async () => { filter = ""; terms = []; search.value = ""; await load(); dlg.showModal(); if (current) markSeen(current); });
  document.getElementById("relClose").addEventListener("click", () => dlg.close());
  dlg.addEventListener("click", (e) => { if (e.target === dlg) dlg.close(); });
})();
