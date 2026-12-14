// Saisie rapide (Alt+J) : « ven EN idioms ex 4 ; MATH test géométrie » écrit chaque texte au bon jour, à côté du bon cours.
// Le même cours saisi une 2e fois le même jour passe à sa 2e heure ; Entrée sur un champ vide recopie le dernier texte sur la 2e heure.
(function () {
  "use strict";
  const iso = (d) => d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0");
  const short = (s) => s.slice(8, 10) + "/" + s.slice(5, 7);
  const ico = (n) => { const s = document.createElementNS("http://www.w3.org/2000/svg", "svg"); s.setAttribute("class", "ic"); const u = document.createElementNS("http://www.w3.org/2000/svg", "use"); u.setAttribute("href", "#i-" + n); s.appendChild(u); return s; };
  const ord = (n) => (n === 1 ? "1re" : n + "e") + " heure";
  let bar = null, input = null, feed = null, last = [], jinfo = null, table = null;
  const post = async (url, body) => { const r = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }); const d = await r.json().catch(() => ({})); if (!r.ok) throw new Error(d.error || "Erreur"); return d; };

  const boxAt = (page, r) => textboxes.find((t) => t.page === page && !t.native && Math.abs(t.y0 - r[1]) < 6 && Math.abs(t.x0 - r[0]) <= 6);
  function strike(res) { // barre (ou rétablit) les périodes d'un cours annulé ; renvoie true si barré
    const same = (sh, st) => sh.page === res.page && sh.kind === "line" && Math.abs(sh.y0 - st[1]) < 3 && Math.abs(sh.x0 - st[0]) < 8;
    const present = shapes.filter((sh) => res.strike.some((st) => same(sh, st)));
    if (present.length) { shapes = shapes.filter((sh) => !present.includes(sh)); return false; }
    res.strike.forEach((st) => shapes.push({ page: res.page, kind: "line", x0: st[0], y0: st[1], x1: st[2], y1: st[3], stroke: "#444444", width: 1.6, fill: null, z: nextZ() }));
    return true;
  }
  function put(res, text, onlyFree, want) { // renvoie la période utilisée (0 = 1re heure) ou -1
    let row = want != null ? want : res.row_rects.findIndex((r) => !boxAt(res.page, r));
    if (row < 0) { if (onlyFree) return -1; row = res.row_rects.length - 1; }
    row = Math.min(row, res.row_rects.length - 1); // plus de période libre : à la suite de la dernière
    const r = res.row_rects[row], same = boxAt(res.page, r);
    if (same) { const l = same.paras[same.paras.length - 1], base = l.map((x) => x.t).join(""); l.push({ t: (base ? " ; " : "") + text }); return row; }
    textboxes.push({ page: res.page, x0: r[0], y0: r[1], x1: r[2], y1: r[3], paras: [[{ t: text }]], ...defaults, size: 12, color: "#000000", fill: null, border: false, z: nextZ(), autow: false });
    return row;
  }

  const locate = (body) => post(`/api/docs/${enc(docName)}/quick-locate`, Array.isArray(body) ? { items: body } : body);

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

  const lab = (date, key, tail) => short(date) + " · " + String(key).toUpperCase() + " · " + tail;
  async function send() {
    const line = input.value.trim();
    if (!line) { repeat(); return; }
    const mr = /^\/\s*rempli(?:r)?\b\s*(.*)$/i.exec(line);
    if (mr) return openTable(mr[1]);
    if (!docName) return sendServer(line);
    let data;
    try { data = await locate({ line, today: iso(new Date()) }); } catch (e) { render([], [e.message]); return; }
    if (!data.days) return sendServer(line); // pas un journal : on écrit dans le journal habituel
    const oks = [], errs = []; let page = 0; last = [];
    data.results.forEach((res, i) => {
      const it = data.items[i];
      if (!res.ok) { errs.push(res.error + (res.codes && res.codes.length ? " — codes : " + res.codes.join(", ") : "")); return; }
      page = res.page;
      if (it.cmd === "strike") { oks.push(lab(res.date, it.key, strike(res) ? "annulé" : "rétabli")); return; }
      const row = put(res, it.text, false);
      oks.push(lab(res.date, it.key, ord(row + 1)));
      last.push({ date: res.date, key: it.key, text: it.text, rows: res.row_rects.length, done: row + 1 });
    });
    if (oks.length) { markDirty(); redraw(); goToPage(page); fetch("/api/journal", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ doc: docName }) }).then(() => loadJournal()).catch(() => {}); }
    if (!errs.length) input.value = "";
    render(oks, errs);
  }

  // ---------- /rempli : tout un jour dans un tableau ----------
  async function openTable(rest) {
    let d;
    const marks = docName ? textboxes.filter((t) => !t.native).concat(shapes).map((t) => ({ page: t.page, y: t.y0 })) : undefined; // ce qui est déjà écrit (même non enregistré)
    try { d = docName ? await post(`/api/docs/${enc(docName)}/quick-days`, { days_line: rest, today: iso(new Date()), marks }) : await post("/api/quick-days", { days_line: rest, today: iso(new Date()) }); } catch (e) { render([], [e.message]); return; }
    closeTable(); feed.replaceChildren(); input.value = "";
    if (!d.days.length) { render([], [], d.note); return; }
    table = document.createElement("div"); table.className = "qk-table";
    const first = [];
    d.days.forEach((day) => {
      const h = document.createElement("div"); h.className = "qk-dh"; h.textContent = day.label; table.appendChild(h);
      if (!day.courses) { const e = document.createElement("div"); e.className = "qk-empty"; e.append(ico("alert"), " " + day.error); table.appendChild(e); return; }
      const t = document.createElement("table");
      day.courses.forEach((c) => c.periods.forEach((n, k) => {
        const tr = document.createElement("tr"), td1 = document.createElement("td"), td2 = document.createElement("td"), td3 = document.createElement("td"), inp = document.createElement("input");
        td1.className = "qk-c"; td1.textContent = c.key; td2.className = "qk-h"; td2.textContent = c.rows > 1 ? ord(k + 1) : "période " + n;
        inp.type = "text"; inp.autocomplete = "off"; inp.spellcheck = true; inp.lang = "fr"; inp.dataset.date = day.date; inp.dataset.key = n; inp.placeholder = k ? "idem ci-dessus" : "";
        td3.appendChild(inp); tr.append(td1, td2, td3);
        if (c.rows > 1 && k < c.rows - 1) { const b = document.createElement("button"); b.type = "button"; b.className = "qk-ibtn qk-dn"; b.title = "Recopier sur l'heure suivante"; b.appendChild(ico("dup")); b.addEventListener("click", () => { const nx = inp.closest("tr").nextElementSibling.querySelector("input"); nx.value = inp.value; nx.focus(); }); const td4 = document.createElement("td"); td4.appendChild(b); tr.appendChild(td4); }
        else tr.appendChild(document.createElement("td"));
        t.appendChild(tr); first.push(inp);
      }));
      table.appendChild(t);
    });
    const foot = document.createElement("div"); foot.className = "qk-tf";
    const ok = document.createElement("button"); ok.type = "button"; ok.className = "qk-fill"; ok.append(ico("check"), " Tout écrire"); ok.addEventListener("click", fillAll);
    const no = document.createElement("button"); no.type = "button"; no.className = "qk-cancel"; no.textContent = "Fermer"; no.addEventListener("click", () => { closeTable(); input.focus(); });
    const tip = document.createElement("span"); tip.className = "qk-tip"; tip.textContent = "Entrée : ligne suivante · Ctrl+Entrée : tout écrire";
    foot.append(tip, no, ok); table.appendChild(foot);
    table.addEventListener("keydown", (e) => {
      e.stopPropagation();
      if (e.key === "Escape") { closeTable(); input.focus(); return; }
      if (e.key !== "Enter" || !(e.target instanceof HTMLInputElement)) return;
      e.preventDefault();
      const all = [...table.querySelectorAll("input")];
      if (e.ctrlKey || e.metaKey) return fillAll();
      const nx = all[all.indexOf(e.target) + 1]; if (nx) nx.focus(); else fillAll();
    });
    bar.querySelector(".qk-row").after(table);
    if (d.note) feed.appendChild(chip("info", "info", d.note));
    if (first[0]) first[0].focus();
  }
  function closeTable() { if (table) { table.remove(); table = null; } }
  async function fillAll() {
    const rows = [...table.querySelectorAll("input")].filter((i) => i.value.trim()).map((i) => ({ date: i.dataset.date, key: +i.dataset.key, text: i.value.trim() }));
    if (!rows.length) { render([], [], "Rien à écrire : remplis au moins une ligne"); return; }
    const oks = [], errs = []; last = [];
    try {
      if (docName) {
        const data = await locate(rows.map((r) => ({ date: r.date, key: r.key })));
        if (!data.days) throw new Error("Ce document n'est pas un journal de classe");
        let page = 0;
        data.results.forEach((res, i) => { if (!res.ok) { errs.push(res.error); return; } put(res, rows[i].text, false, 0); page = res.page; oks.push(lab(res.date, "p" + rows[i].key, "écrit")); });
        if (oks.length) { markDirty(); redraw(); goToPage(page); }
      } else {
        const d = await post("/api/quick", { rows: rows.map((r) => ({ ...r, row: 0 })), today: iso(new Date()) });
        d.placed.forEach((p) => oks.push(lab(p.date, "p" + p.key, "écrit"))); errs.push(...d.errors);
      }
    } catch (e) { errs.push(e.message); }
    if (!errs.length) closeTable();
    render([oks.length + " ligne" + (oks.length > 1 ? "s" : "") + " écrite" + (oks.length > 1 ? "s" : "")].slice(0, oks.length ? 1 : 0), errs);
  }

  async function sendServer(line) { // sans ouvrir le document : PDM écrit dans le brouillon du journal
    try {
      const r = await fetch("/api/quick", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ line, today: iso(new Date()) }) });
      const d = await r.json(); if (!r.ok) { render([], [d.error || "Échec"]); return; }
      last = d.placed.filter((p) => !p.cmd).map((p) => ({ date: p.date, key: p.key, text: p.text, rows: p.rows, done: p.done }));
      if (!d.errors.length) input.value = "";
      render(d.placed.map((p) => lab(p.date, p.key, p.cmd ? (p.on ? "annulé" : "rétabli") : ord(p.done))), d.errors);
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
      '<div class="qk-row"><input id="quickInput" type="text" autocomplete="off" spellcheck="true" lang="fr" placeholder="ven EN idioms ex 4 ; /étude MATH ; /rempli demain"><button type="button" class="qk-ibtn qk-undo" aria-label="Annuler" title="Annuler (Ctrl+Z)"></button><button type="button" class="qk-go" aria-label="Écrire" title="Écrire (Entrée)"></button></div>' +
      '<div class="qk-feed"></div><div class="qk-help" hidden>Jour : lun… ven, hier ou 12/12 (sans jour = aujourd’hui). Puis le cours (MATH, MTH, maths… ou le n° de période) et le texte. Plusieurs cours : sépare par « ; ». Le même cours une 2e fois le même jour va à sa 2e heure. Entrée sur un champ vide recopie le dernier texte sur la 2e heure (rien pour un cours d’une heure). Jours : hier, avant-hier, demain, après-demain, +3 / -2, « ven prochain », « mar passé », « lun s+2 ». /étude [jour] CODE barre (ou rétablit) un cours annulé. /rempli [jours] ouvre un tableau pour remplir toute la journée ; /rempli tout ven ouvre tous les jours encore vides jusqu’à vendredi (les jours déjà remplis, même à moitié, sont ignorés).</div>';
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
    if (open) { input.focus(); loadJournal(); } else closeTable();
  }
  document.getElementById("quickBtn")?.addEventListener("click", () => toggle());
  document.addEventListener("keydown", (e) => { if (e.altKey && !e.ctrlKey && !e.metaKey && (e.key === "j" || e.key === "J") && !e.isComposing) { e.preventDefault(); toggle(); } });
})();
