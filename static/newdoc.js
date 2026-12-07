// « Nouveau PDF vierge » : format, orientation, nombre de pages et fond au choix, puis le document s'ouvre.
(function () {
  "use strict";
  const FORMATS = [["a4", "A4 (210 × 297 mm)"], ["a5", "A5 (148 × 210 mm)"], ["a3", "A3 (297 × 420 mm)"], ["a6", "A6 (105 × 148 mm)"], ["letter", "Lettre US (216 × 279 mm)"], ["legal", "Legal US (216 × 356 mm)"]];
  const BGS = [["blank", "Blanc"], ["lines", "Lignes"], ["grid", "Carreaux"]];

  function seg(options, value) {
    const wrap = document.createElement("div"); wrap.className = "modes"; let cur = value;
    options.forEach(([v, l]) => {
      const b = document.createElement("button"); b.type = "button"; b.className = "seg-btn" + (v === value ? " active" : ""); b.textContent = l; b.dataset.v = v;
      b.addEventListener("click", () => { cur = v; wrap.querySelectorAll(".seg-btn").forEach((x) => x.classList.toggle("active", x === b)); });
      wrap.appendChild(b);
    });
    return { el: wrap, get: () => cur };
  }
  function row(label, control) {
    const r = document.createElement("div"); r.className = "nd-row";
    const s = document.createElement("span"); s.textContent = label; r.append(s, control); return r;
  }

  async function newBlankPdf() {
    const back = document.createElement("div"); back.className = "dlg-back";
    const box = document.createElement("div"); box.className = "dlg nd"; box.setAttribute("role", "dialog"); box.setAttribute("aria-modal", "true");
    const title = document.createElement("div"); title.className = "dlg-title"; title.textContent = "Nouveau PDF vierge";
    const name = document.createElement("input"); name.type = "text"; name.className = "dlg-input"; name.placeholder = "Nom du document"; name.value = "Document vierge"; name.spellcheck = false;
    const fmt = document.createElement("select"); fmt.className = "dlg-input";
    FORMATS.forEach(([v, l]) => fmt.appendChild(Object.assign(document.createElement("option"), { value: v, textContent: l })));
    const orient = seg([["p", "Portrait"], ["l", "Paysage"]], "p");
    const pages = document.createElement("input"); pages.type = "number"; pages.min = 1; pages.max = 200; pages.value = 1; pages.className = "dlg-input nd-num";
    const bg = seg(BGS, (typeof prefs !== "undefined" && ["lines", "grid"].includes(prefs.sheetBg)) ? prefs.sheetBg : "blank");
    const btns = document.createElement("div"); btns.className = "dlg-btns";
    const no = Object.assign(document.createElement("button"), { type: "button", className: "dlg-cancel", textContent: "Annuler" });
    const ok = Object.assign(document.createElement("button"), { type: "button", className: "dlg-ok", textContent: "Créer" });
    btns.append(no, ok);
    box.append(title, name, row("Format", fmt), row("Orientation", orient.el), row("Pages", pages), row("Fond", bg.el), btns);
    back.appendChild(box); document.body.appendChild(back);
    const prev = document.activeElement;
    const close = () => { back.remove(); document.removeEventListener("keydown", onKey, true); try { prev?.focus?.({ preventScroll: true }); } catch (e) {} };
    const create = async () => {
      ok.disabled = true;
      const r = await fetch("/api/docs/new", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name: name.value, format: fmt.value, landscape: orient.get() === "l", pages: Number(pages.value) || 1, bg: bg.get(), folder: (typeof cwd !== "undefined" && cwd) || "" }) });
      const d = await r.json().catch(() => ({}));
      if (!r.ok) { ok.disabled = false; fail(d.error || "Création impossible"); return; }
      close();
      await openDoc(d.name);
    };
    const onKey = (e) => {
      if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); close(); }
      else if (e.key === "Enter" && !e.target.classList.contains("dlg-cancel") && !e.target.classList.contains("dlg-ok")) { e.preventDefault(); e.stopPropagation(); create(); }
    };
    document.addEventListener("keydown", onKey, true);
    back.addEventListener("mousedown", (e) => { if (e.target === back) close(); });
    no.addEventListener("click", close); ok.addEventListener("click", create);
    name.focus(); name.select();
  }
  window.newBlankPdf = newBlankPdf;
  document.getElementById("newPdf")?.addEventListener("click", newBlankPdf);
})();
