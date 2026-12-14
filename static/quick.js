// Saisie rapide (Alt+J) : « ven EN idioms ex 4 ; MATH test géométrie » écrit chaque texte au bon jour, à côté du bon cours.
// Le même cours saisi une 2e fois le même jour passe à sa 2e heure ; Entrée sur un champ vide recopie le dernier texte sur la 2e heure.
(function () {
  "use strict";
  const DAYS = { lun: 1, mar: 2, mer: 3, jeu: 4, ven: 5, sam: 6, dim: 0 };
  const DAY_RE = /^(aujourd'?hui|auj|hier|lun|mar|mer|jeu|ven|sam|dim|\d{1,2}[\/.-]\d{1,2}(?:[\/.-]\d{2,4})?)(?=\s|$)\s*/i;
  const iso = (d) => d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0");
  const short = (s) => s.slice(8, 10) + "/" + s.slice(5, 7);
  const ico = (n) => { const s = document.createElementNS("http://www.w3.org/2000/svg", "svg"); s.setAttribute("class", "ic"); const u = document.createElementNS("http://www.w3.org/2000/svg", "use"); u.setAttribute("href", "#i-" + n); s.appendChild(u); return s; };
  const ord = (n) => (n === 1 ? "1re" : n + "e") + " heure";
  let bar = null, input = null, feed = null, last = [], jinfo = null;

  function resolveDay(tok) {
    const now = new Date(); now.setHours(12, 0, 0, 0);
    if (!tok) return new Date(now);
    const t = tok.toLowerCase().replace(/\.$/, "");
    if (t === "hier") { now.setDate(now.getDate() - 1); return now; }
    if (t.startsWith("auj")) return now;
    const w = DAYS[t.slice(0, 3)];
    if (w !== undefined && /^[a-z]/.test(t)) { const back = (now.getDay() - w + 7) % 7; now.setDate(now.getDate() - back); return now; }
    const m = /^(\d{1,2})[\/.-](\d{1,2})(?:[\/.-](\d{2,4}))?$/.exec(t);
    if (!m) return null;
    const day = +m[1], mon = +m[2];
    let year = m[3] ? +m[3] : (mon >= 8 ? (now.getMonth() >= 7 ? now.getFullYear() : now.getFullYear() - 1) : (now.getMonth() >= 7 ? now.getFullYear() + 1 : now.getFullYear()));
    if (year < 100) year += 2000;
    return new Date(year, mon - 1, day, 12);
  }

  function parse(line) { // « ven EN idioms ; MATH test » -> [{date, key, text, fallback}]
    const out = []; let cur = { date: resolveDay(""), fallback: true };
    for (let seg of line.split(/\s*[;\n]\s*/)) {
      seg = seg.trim(); if (!seg) continue;
      const m = DAY_RE.exec(seg);
      if (m) { const d = resolveDay(m[1]); if (!d) return { error: "Date non comprise : " + m[1] }; cur = { date: d, fallback: /^(auj|aujourd)/i.test(m[1]) }; seg = seg.slice(m[0].length); }
      const parts = /^(\S+)\s+([\s\S]+)$/.exec(seg);
      if (!parts) return { error: "« " + seg + " » : il manque le texte (exemple : EN idioms ex 4)" };
      out.push({ date: iso(cur.date), key: /^\d{1,2}$/.test(parts[1]) ? +parts[1] : parts[1], text: parts[2].trim(), fallback: cur.fallback });
    }
    return out.length ? { items: out } : { error: "Rien à écrire" };
  }

  const boxAt = (page, r) => textboxes.find((t) => t.page === page && !t.native && Math.abs(t.y0 - r[1]) < 6 && Math.abs(t.x0 - r[0]) <= 6);
  function put(res, text, onlyFree) { // renvoie la période utilisée (0 = 1re heure) ou -1
    let row = res.row_rects.findIndex((r) => !boxAt(res.page, r));
    if (row < 0) { if (onlyFree) return -1; row = res.row_rects.length - 1; } // plus de période libre : à la suite de la dernière
    const r = res.row_rects[row], same = boxAt(res.page, r);
    if (same) { const l = same.paras[same.paras.length - 1], base = l.map((x) => x.t).join(""); l.push({ t: (base ? " ; " : "") + text }); return row; }
    textboxes.push({ page: res.page, x0: r[0], y0: r[1], x1: r[2], y1: r[3], paras: [[{ t: text }]], ...defaults, size: 12, color: "#000000", fill: null, border: false, z: nextZ(), autow: false });
    return row;
  }

  async function locate(items) {
    const r = await fetch(`/api/docs/${enc(docName)}/quick-locate`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ items }) });
    const d = await r.json(); if (!r.ok) throw new Error(d.error || "Erreur"); return d;
  }

  // ---------- Affichage du résultat : pastilles avec icônes ----------
  function chip(kind, icon, text) { const c = document.createElement("span"); c.className = "qk-chip " + kind; c.appendChild(ico(icon)); c.append(" " + text); return c; }
  function render(oks, errs, note) {
    feed.replaceChildren();
    oks.forEach((t) => feed.appendChild(chip("ok", "check", t)));
    errs.forEach((t) => feed.appendChild(chip("err", "alert", t)));
    if (note) feed.appendChild(chip("info", "info", note));
    const more = last.filter((x) => x.done < x.rows);
    if (more.length) { const b = document.createElement("button"); b.type = "button"; b.className = "qk-chip rep"; b.append(ico("dup"), " Entrée : recopier sur la " + ord(more[0].done + 1)); b.addEventListener("click", repeat); feed.appendChild(b); }
  }

  async function repeat() {
    const pend = last.filter((x) => x.done < x.rows);
    if (!pend.length) { render([], [], last.length ? "Rien à recopier : cours d'une heure" : "Rien à recopier"); return; }
    if (docName) {
      let data; try { data = await locate(pend.map((x) => ({ date: x.date, key: x.key }))); } catch (e) { render([], [e.message]); return; }
      const oks = []; let page = 0;
      data.results.forEach((res, i) => { if (!res.ok) return; const row = put(res, pend[i].text, true); if (row >= 0) { pend[i].done = row + 1; oks.push(short(res.date) + " · " + String(pend[i].key).toUpperCase() + " · " + ord(row + 1)); page = res.page; } });
      if (oks.length) { markDirty(); redraw(); goToPage(page); }
      render(oks, [], oks.length ? "" : "Rien à recopier"); return;
    }
    try {
      const r = await fetch("/api/quick", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ repeat: pend.map((x) => ({ date: x.date, key: x.key, text: x.text })) }) });
      const d = await r.json(); if (!r.ok) { render([], [d.error || "Échec"]); return; }
      d.placed.forEach((p) => { const m = last.find((x) => x.date === p.date && String(x.key) === String(p.key)); if (m) m.done = p.done; });
      render(d.placed.map((p) => short(p.date) + " · " + String(p.key).toUpperCase() + " · " + ord(p.done)), d.errors, d.placed.length ? "" : "Rien à recopier");
    } catch (e) { render([], [e.message]); }
  }

  async function send() {
    const line = input.value.trim();
    if (!line) { repeat(); return; }
    const p = parse(line); if (p.error) { render([], [p.error]); return; }
    if (!docName) return sendServer(line);
    let data;
    try { data = await locate(p.items.map(({ date, key, fallback }) => ({ date, key, fallback }))); } catch (e) { render([], [e.message]); return; }
    if (!data.days) return sendServer(line); // pas un journal : on écrit dans le journal habituel
    const oks = [], errs = []; let page = 0; last = [];
    data.results.forEach((res, i) => {
      const it = p.items[i];
      if (!res.ok) { errs.push(res.error + (res.codes && res.codes.length ? " — codes : " + res.codes.join(", ") : "")); return; }
      const row = put(res, it.text, false); page = res.page;
      oks.push(short(res.date) + " · " + String(it.key).toUpperCase() + " · " + ord(row + 1));
      last.push({ date: res.date, key: it.key, text: it.text, rows: res.row_rects.length, done: row + 1 });
    });
    if (oks.length) { markDirty(); redraw(); goToPage(page); fetch("/api/journal", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ doc: docName }) }).then(() => loadJournal()).catch(() => {}); }
    if (!errs.length) input.value = "";
    render(oks, errs);
  }

  async function sendServer(line) { // sans ouvrir le document : PDM écrit dans le brouillon du journal
    try {
      const r = await fetch("/api/quick", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ line, today: iso(new Date()) }) });
      const d = await r.json(); if (!r.ok) { render([], [d.error || "Échec"]); return; }
      last = d.placed.map((p) => ({ date: p.date, key: p.key, text: p.text, rows: p.rows, done: p.done }));
      if (!d.errors.length) input.value = "";
      render(d.placed.map((p) => short(p.date) + " · " + String(p.key).toUpperCase() + " · " + ord(p.done)), d.errors);
    } catch (e) { render([], [e.message]); }
  }

  // ---------- Journal utilisé ----------
  async function loadJournal(set) {
    try {
      const r = await fetch("/api/journal", set ? { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ doc: set }) } : undefined);
      jinfo = await r.json(); if (!r.ok) { render([], [jinfo.error || "Échec"]); return; }
    } catch (e) { return; }
    bar.querySelector(".qk-jname").textContent = jinfo.doc ? jinfo.doc.replace(/\.pdf$/i, "") : "aucun : choisis-en un";
    const sel = bar.querySelector(".qk-sel"); sel.replaceChildren();
    (jinfo.docs || []).forEach((n) => { const o = document.createElement("option"); o.value = n; o.textContent = n.replace(/\.pdf$/i, ""); if (n === jinfo.doc) o.selected = true; sel.appendChild(o); });
  }

  function build() {
    bar = document.createElement("div"); bar.id = "quickBar"; bar.hidden = true;
    bar.innerHTML = '<div class="qk-top"><span class="qk-title"></span><button type="button" class="qk-jbtn" title="Changer de journal"><span class="qk-bk"></span><b class="qk-jname">…</b></button><select class="qk-sel" hidden aria-label="Choisir le journal de classe"></select><span class="qk-grow"></span><button type="button" class="qk-ibtn qk-info" aria-label="Aide" title="Aide"></button><button type="button" class="qk-ibtn qk-x" aria-label="Fermer" title="Fermer (Échap)"></button></div>' +
      '<div class="qk-row"><input id="quickInput" type="text" autocomplete="off" spellcheck="true" lang="fr" placeholder="ven EN idioms ex 4 ; MATH test géométrie"><button type="button" class="qk-ibtn qk-undo" aria-label="Annuler" title="Annuler (Ctrl+Z)"></button><button type="button" class="qk-go" aria-label="Écrire" title="Écrire (Entrée)"></button></div>' +
      '<div class="qk-feed"></div><div class="qk-help" hidden>Jour : lun… ven, hier ou 12/12 (sans jour = aujourd’hui). Puis le cours (MATH, MTH, maths… ou le n° de période) et le texte. Plusieurs cours : sépare par « ; ». Le même cours une 2e fois le même jour va à sa 2e heure. Entrée sur un champ vide recopie le dernier texte sur la 2e heure (rien pour un cours d’une heure).</div>';
    document.body.appendChild(bar);
    bar.querySelector(".qk-title").append(ico("bolt"), " Saisie rapide");
    bar.querySelector(".qk-bk").appendChild(ico("book"));
    bar.querySelector(".qk-info").appendChild(ico("info")); bar.querySelector(".qk-x").appendChild(ico("close")); bar.querySelector(".qk-go").appendChild(ico("enter")); bar.querySelector(".qk-undo").appendChild(ico("undo"));
    bar.querySelector(".qk-undo").addEventListener("click", () => { const u = document.getElementById("undo"); if (u && !u.disabled) u.click(); });
    input = bar.querySelector("#quickInput"); feed = bar.querySelector(".qk-feed");
    input.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); send(); } else if (e.key === "Escape") toggle(false); e.stopPropagation(); });
    bar.querySelector(".qk-go").addEventListener("click", send);
    bar.querySelector(".qk-x").addEventListener("click", () => toggle(false));
    bar.querySelector(".qk-info").addEventListener("click", () => { const h = bar.querySelector(".qk-help"); h.hidden = !h.hidden; });
    const sel = bar.querySelector(".qk-sel");
    bar.querySelector(".qk-jbtn").addEventListener("click", () => { sel.hidden = !sel.hidden; if (!sel.hidden) sel.focus(); });
    sel.addEventListener("change", async () => { await loadJournal(sel.value); sel.hidden = true; render([], [], "Journal : " + sel.value.replace(/\.pdf$/i, "")); input.focus(); });
  }
  function toggle(on) {
    if (!bar) build();
    const open = on === undefined ? bar.hidden : on;
    bar.hidden = !open;
    const b = document.getElementById("quickBtn"); if (b) b.setAttribute("aria-pressed", String(open));
    if (open) { input.focus(); loadJournal(); }
  }
  window.quickEntryParse = parse; // pour les tests
  document.getElementById("quickBtn")?.addEventListener("click", () => toggle());
  document.addEventListener("keydown", (e) => { if (e.altKey && !e.ctrlKey && !e.metaKey && (e.key === "j" || e.key === "J") && !e.isComposing) { e.preventDefault(); toggle(); } });
})();
