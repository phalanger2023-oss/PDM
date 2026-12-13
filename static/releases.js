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
  let filter = "", list = [];
  const bar = mk("div", "rel-filters"), wrap = mk("div", "rel-list");
  body.append(bar, wrap);

  const draw = () => {
    const seenIdx = list.findIndex((r) => r.version === seen());
    const isNew = (k) => k === 0 || (seenIdx > 0 && k < seenIdx); // dernière version + tout ce qui est plus récent que la dernière visite
    const chips = [["", "Tout"], ...SECTIONS].map(([k, label]) => { const b = mk("button", "rel-chip" + (filter === k ? " on" : ""), label); b.type = "button"; b.addEventListener("click", () => { filter = k; draw(); }); return b; });
    const all = mk("button", "rel-chip", "Tout déplier / replier"); all.type = "button";
    all.addEventListener("click", () => { const ds = [...wrap.querySelectorAll("details.rel")]; const open = ds.some((d) => !d.open); ds.forEach((d) => { d.open = open; }); });
    bar.replaceChildren(...chips, mk("span", "rel-spacer"), all);
    const rows = list.map((rel, k) => {
      const secs = SECTIONS.filter(([key]) => (rel[key] || []).length && (!filter || filter === key));
      if (!secs.length) return null;
      const det = mk("details", "rel"); det.open = isNew(k) || !!filter;
      const sum = mk("summary", "rel-head");
      sum.append(mk("h3", "", "Alpha " + rel.version));
      if (k === 0) sum.append(mk("span", "rel-tag", "Dernière version"));
      else if (seenIdx > 0 && k < seenIdx) sum.append(mk("span", "rel-tag", "Nouveau"));
      if (rel.date) sum.append(mk("span", "rel-date", fmt(rel.date)));
      sum.append(mk("span", "rel-counts", SECTIONS.filter(([key]) => (rel[key] || []).length).map(([key, label]) => rel[key].length + " " + label.toLowerCase()).join(" · ")));
      det.append(sum);
      for (const [key, label] of secs) {
        const blk = mk("div", "rel-block"); blk.append(mk("h4", "", label));
        const ul = mk("ul"); rel[key].forEach((t) => ul.append(mk("li", "", t))); blk.append(ul); det.append(blk);
      }
      return det;
    }).filter(Boolean);
    wrap.replaceChildren(...(rows.length ? rows : [mk("p", "muted", "Aucune entrée de ce type.")]));
  };
  async function load() {
    const r = await fetch("/api/releases");
    if (!r.ok) { wrap.textContent = "Impossible de charger les notes de version."; return; }
    const d = await r.json(); list = d.releases; current = d.version; draw();
  }
  btn.addEventListener("click", async () => { filter = ""; await load(); dlg.showModal(); if (current) markSeen(current); });
  document.getElementById("relClose").addEventListener("click", () => dlg.close());
  dlg.addEventListener("click", (e) => { if (e.target === dlg) dlg.close(); });
})();
