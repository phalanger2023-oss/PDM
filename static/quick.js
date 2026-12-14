// Saisie rapide (Alt+J) : « ven EN idioms ex 4 ; MATH test géométrie » écrit chaque texte au bon endroit du journal de classe.
(function () {
  "use strict";
  const DAYS = { lun: 1, mar: 2, mer: 3, jeu: 4, ven: 5, sam: 6, dim: 0 };
  const DAY_RE = /^(aujourd'?hui|auj|hier|lun|mar|mer|jeu|ven|sam|dim|\d{1,2}[\/.-]\d{1,2}(?:[\/.-]\d{2,4})?)(?=\s|$)\s*/i;
  const iso = (d) => d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0");
  const short = (s) => s.slice(8, 10) + "/" + s.slice(5, 7);
  let bar = null, input = null, msg = null;

  function resolveDay(tok) {
    const now = new Date(); now.setHours(12, 0, 0, 0);
    if (!tok) return new Date(now);
    const t = tok.toLowerCase().replace(/\.$/, "");
    if (t === "hier") { now.setDate(now.getDate() - 1); return now; }
    if (t.startsWith("auj")) return now;
    const w = DAYS[t.slice(0, 3)];
    if (w !== undefined && /^[a-z]/.test(t)) { // le jour de la semaine le plus récent (aujourd'hui compris)
      const back = (now.getDay() - w + 7) % 7; now.setDate(now.getDate() - back); return now;
    }
    const m = /^(\d{1,2})[\/.-](\d{1,2})(?:[\/.-](\d{2,4}))?$/.exec(t);
    if (!m) return null;
    const day = +m[1], mon = +m[2];
    let year = m[3] ? +m[3] : (mon >= 8 ? (now.getMonth() >= 7 ? now.getFullYear() : now.getFullYear() - 1) : (now.getMonth() >= 7 ? now.getFullYear() + 1 : now.getFullYear()));
    if (year < 100) year += 2000;
    return new Date(year, mon - 1, day, 12);
  }

  // « ven EN idioms ; MATH test ; mar 3 devoir » -> [{date, key, text, fallback}]
  function parse(line) {
    const out = []; let cur = { tok: "", date: resolveDay(""), fallback: true };
    for (let seg of line.split(/\s*[;\n]\s*/)) {
      seg = seg.trim(); if (!seg) continue;
      const m = DAY_RE.exec(seg);
      if (m) { const d = resolveDay(m[1]); if (!d) return { error: "Date non comprise : " + m[1] }; cur = { date: d, fallback: /^(auj|aujourd)/i.test(m[1]) }; seg = seg.slice(m[0].length); }
      const parts = /^(\S+)\s+([\s\S]+)$/.exec(seg);
      if (!parts) return { error: "« " + seg + " » : il manque le texte (exemple : EN idioms ex 4)" };
      const key = /^\d{1,2}$/.test(parts[1]) ? +parts[1] : parts[1];
      out.push({ date: iso(cur.date), key, text: parts[2].trim(), fallback: cur.fallback });
    }
    return out.length ? { items: out } : { error: "Rien à écrire" };
  }

  function put(res, text) { // écrit dans la zone existante de la même ligne, sinon en crée une
    const [x0, y0, x1, y1] = res.rect;
    const same = textboxes.find((t) => t.page === res.page && !t.native && Math.abs(t.y0 - y0) < 6 && t.x0 >= x0 - 6 && t.x0 <= x0 + 6);
    if (same) {
      const last = same.paras[same.paras.length - 1], base = last.map((r) => r.t).join("");
      last.push({ t: (base ? " ; " : "") + text });
      return same;
    }
    const tb = { page: res.page, x0, y0, x1, y1, paras: [[{ t: text }]], ...defaults, size: 12, color: "#000000", fill: null, border: false, z: nextZ(), autow: false };
    textboxes.push(tb);
    return tb;
  }

  async function send() {
    const line = input.value.trim(); if (!line) return;
    const p = parse(line); if (p.error) { show(p.error, true); return; }
    if (!docName) return sendServer(line); // aucun document ouvert : on écrit directement dans le journal
    let data;
    try {
      const r = await fetch(`/api/docs/${enc(docName)}/quick-locate`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ items: p.items.map(({ date, key, fallback }) => ({ date, key, fallback })) }) });
      data = await r.json(); if (!r.ok) throw new Error(data.error || "Erreur");
    } catch (e) { show("Échec : " + e.message, true); return; }
    if (!data.days) return sendServer(line); // ce document n'est pas un journal (aucune page datée) : on écrit dans le journal habituel
    const ok = [], bad = []; let lastPage = 0;
    data.results.forEach((res, i) => {
      const it = p.items[i];
      if (!res.ok) { bad.push(res.error + (res.codes && res.codes.length ? " — codes ce jour : " + res.codes.join(", ") : "")); return; }
      put(res, it.text); lastPage = res.page; ok.push(short(res.date) + " " + String(it.key).toUpperCase());
    });
    if (ok.length) { markDirty(); redraw(); goToPage(lastPage); fetch("/api/journal", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ doc: docName }) }).then(() => loadJournal()).catch(() => {}); }
    if (!bad.length) input.value = "";
    show((ok.length ? "✓ " + ok.join(" · ") : "") + (bad.length ? (ok.length ? "  ✗ " : "✗ ") + bad.join(" ; ") : ""), !!bad.length);
  }

  async function sendServer(line) { // sans ouvrir le document : PDM écrit dans le brouillon du journal
    try {
      const r = await fetch("/api/quick", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ line, today: iso(new Date()) }) });
      const d = await r.json(); if (!r.ok) { show(d.error || "Échec", true); return; }
      if (!d.errors.length) input.value = "";
      show((d.ok.length ? "✓ " + d.ok.join(" · ") + " (dans " + d.doc.replace(/\.pdf$/i, "") + ")" : "") + (d.errors.length ? (d.ok.length ? "  ✗ " : "✗ ") + d.errors.join(" ; ") : ""), !!d.errors.length);
    } catch (e) { show("Échec : " + e.message, true); }
  }

  function show(t, err) { msg.textContent = t; msg.className = "qk-msg" + (err ? " err" : ""); }

  function build() {
    bar = document.createElement("div"); bar.id = "quickBar"; bar.hidden = true;
    bar.innerHTML = '<div class="qk-row"><input id="quickInput" type="text" autocomplete="off" spellcheck="true" lang="fr" placeholder="ven EN idioms ex 4 ; MATH test géométrie"><button type="button" class="qk-go">Écrire</button><button type="button" class="qk-undo" title="Annuler (Ctrl+Z)">↩</button><button type="button" class="qk-x" aria-label="Fermer">✕</button></div><div class="qk-jr"><span>Journal : <b class="qk-jname">…</b></span> <button type="button" class="qk-chg">Changer</button><select class="qk-sel" hidden aria-label="Choisir le journal de classe"></select></div><div class="qk-msg"></div><div class="qk-help">Jour (lun… ven, hier, 12/12) puis CODE ou n° de période + texte ; plusieurs : sépare par « ; ». Sans jour = aujourd’hui.</div>';
    document.body.appendChild(bar);
    input = bar.querySelector("#quickInput"); msg = bar.querySelector(".qk-msg");
    input.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); send(); } else if (e.key === "Escape") toggle(false); e.stopPropagation(); });
    bar.querySelector(".qk-go").addEventListener("click", send);
    bar.querySelector(".qk-undo").addEventListener("click", () => { const u = document.getElementById("undo"); if (u && !u.disabled) u.click(); });
    bar.querySelector(".qk-x").addEventListener("click", () => toggle(false));
    wireJournal();
  }
  let jinfo = null;
  async function loadJournal(set) {
    try {
      const r = await fetch("/api/journal", set ? { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ doc: set }) } : undefined);
      jinfo = await r.json(); if (!r.ok) { show(jinfo.error || "Échec", true); return; }
    } catch (e) { return; }
    bar.querySelector(".qk-jname").textContent = jinfo.doc ? jinfo.doc.replace(/\.pdf$/i, "") : "aucun (choisis-en un)";
    const sel = bar.querySelector(".qk-sel"); sel.replaceChildren();
    (jinfo.docs || []).forEach((n) => { const o = document.createElement("option"); o.value = n; o.textContent = n.replace(/\.pdf$/i, ""); if (n === jinfo.doc) o.selected = true; sel.appendChild(o); });
  }
  function wireJournal() {
    const sel = bar.querySelector(".qk-sel"), chg = bar.querySelector(".qk-chg");
    chg.addEventListener("click", () => { sel.hidden = !sel.hidden; if (!sel.hidden) sel.focus(); });
    sel.addEventListener("change", async () => { await loadJournal(sel.value); sel.hidden = true; show("✓ Journal changé : " + sel.value.replace(/\.pdf$/i, ""), false); input.focus(); });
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
