// Éditeur de texte, suite : interligne, casse, formules, rechercher/remplacer, compteur de mots,
// saisie rapide façon Markdown (# + espace = titre, - + espace = puces, 1. + espace = liste numérotée…) et raccourcis clavier.
(function () {
  "use strict";
  if (typeof txPaper === "undefined") return;
  try { document.execCommand("defaultParagraphSeparator", false, "p"); } catch (e) {}  // Entrée crée un vrai paragraphe (pas des <div> imbriqués)
  tsep();
  tsel("Interligne", [["", "Interligne"], ["1", "Simple"], ["1.15", "1,15"], ["1.5", "1,5"], ["2", "Double"]], (v) => { if (v) setLineHeight(v); }, "96px");
  tsel("Changer la casse", [["", "Aa"], ["up", "MAJUSCULES"], ["low", "minuscules"], ["cap", "Première Lettre"]], (v) => { if (v) changeCase(v); }, "70px");
  tbtn("Σ", "Insérer une formule (Ctrl+M) : saisie visuelle ou en code, chimie comprise", insertFormula);
  tbtn("⌕", "Rechercher et remplacer (Ctrl+H)", findReplace);
  tbtn("⏎", "Saut de page : ce qui suit commence sur une nouvelle page du PDF exporté", () => { cmd("insertHTML", '<hr class="pagebreak"><p><br></p>'); txChanged(); });

  const BLOCKS = "p,h1,h2,h3,li,blockquote";
  function selBlocks() {
    const sel = getSelection(); if (!sel.rangeCount) return [];
    const r = sel.getRangeAt(0);
    let list = [...txPaper.querySelectorAll(BLOCKS)].filter((b) => r.intersectsNode(b));
    if (!list.length) { const b = closest(BLOCKS); if (b) list = [b]; }
    return list;
  }
  function setLineHeight(v) { selBlocks().forEach((b) => { b.style.lineHeight = v === "1" ? "" : v; }); txChanged(); }
  function changeCase(kind) {
    const sel = getSelection(); if (!sel.rangeCount || sel.isCollapsed || !inEditor()) return;
    const r = sel.getRangeAt(0), walker = document.createTreeWalker(r.commonAncestorContainer.nodeType === 3 ? r.commonAncestorContainer.parentNode : r.commonAncestorContainer, NodeFilter.SHOW_TEXT);
    const f = (s) => kind === "up" ? s.toUpperCase() : kind === "low" ? s.toLowerCase() : s.toLowerCase().replace(/(^|[\s'’(«-])(\p{L})/gu, (_m, a, b) => a + b.toUpperCase());
    const nodes = []; while (walker.nextNode()) if (r.intersectsNode(walker.currentNode)) nodes.push(walker.currentNode);
    nodes.forEach((n) => {
      const a = n === r.startContainer ? r.startOffset : 0, z = n === r.endContainer ? r.endOffset : n.nodeValue.length;
      n.nodeValue = n.nodeValue.slice(0, a) + f(n.nodeValue.slice(a, z)) + n.nodeValue.slice(z);
    });
    txChanged();
  }

  // ---------- formule : l'éditeur de formules (M) renvoie une image nette, le code reste dans « alt » ----------
  function insertFormula() {
    if (typeof mathEditDetached !== "function") { fail("L'éditeur de formules n'est pas chargé."); return; }
    const sel = getSelection(), saved = sel.rangeCount && inEditor() ? sel.getRangeAt(0).cloneRange() : null;
    mathEditDetached("", async (latex) => {
      if (!latex) return;
      try {
        const p = await mathToPng(latex);
        txPaper.focus();
        if (saved) { const s = getSelection(); s.removeAllRanges(); s.addRange(saved); }
        cmd("insertHTML", `<img src="${p.data}" alt="${latex.replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/</g, "&lt;")}" style="width:${p.w.toFixed(1)}px;vertical-align:middle">&nbsp;`);
        txChanged();
      } catch (e) { fail("Formule invalide : elle n'a pas été insérée."); }
    });
  }

  // ---------- rechercher / remplacer ----------
  async function findReplace() {
    const sel = getSelection(), seed = sel.rangeCount && !sel.isCollapsed && inEditor() ? sel.toString().slice(0, 60) : "";
    const what = await askText({ title: "Rechercher et remplacer", label: "Texte à chercher", value: seed, ok: "Suivant" });
    if (!what) return;
    const by = await askText({ title: "Rechercher et remplacer", label: `Remplacer « ${what.slice(0, 30)} » par (laisser vide pour supprimer)`, value: "", ok: "Tout remplacer" });
    if (by === null) return;
    const re = new RegExp(what.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"), "gi");
    const walker = document.createTreeWalker(txPaper, NodeFilter.SHOW_TEXT); const nodes = []; let n = 0;
    while (walker.nextNode()) nodes.push(walker.currentNode);
    nodes.forEach((t) => { const c = t.nodeValue.match(re); if (c) { n += c.length; t.nodeValue = t.nodeValue.replace(re, () => by); } });
    notify(n ? `${n} remplacement${n > 1 ? "s" : ""}` : "Aucune occurrence trouvée", n ? "ok" : "error", 2500);
    if (n) txChanged();
  }

  // ---------- compteur de mots ----------
  const count = Object.assign(document.createElement("span"), { id: "txCount", className: "tx-count" });
  txState.after(count);
  function recount() {
    const t = (txPaper.innerText || "").trim(), w = t ? t.split(/\s+/).length : 0;
    count.textContent = `${w} mot${w > 1 ? "s" : ""} · ${t.replace(/\s/g, "").length} caractères`;
  }
  txPaper.addEventListener("input", recount);
  new MutationObserver(() => { if (document.body.dataset.view === "text") recount(); }).observe(txPaper, { childList: true });
  recount();

  // ---------- saisie rapide façon Markdown ----------
  function blockStartText() {
    const sel = getSelection(); if (!sel.rangeCount || !sel.isCollapsed) return null;
    const b = closest("p,div,h1,h2,h3,li"); if (!b || b === txPaper) return null;
    const r = document.createRange(); r.selectNodeContents(b); r.setEnd(sel.anchorNode, sel.anchorOffset);
    return { b, text: r.toString(), r };
  }
  function eraseMarker(x) { // enlève « # », « - »… et remet le curseur au début du paragraphe, vide mais bien présent
    x.r.deleteContents();
    if (!x.b.textContent && !x.b.querySelector("br")) x.b.appendChild(document.createElement("br"));
    const r = document.createRange(); r.setStart(x.b, 0); r.collapse(true);
    const s = getSelection(); s.removeAllRanges(); s.addRange(r);
  }
  txPaper.addEventListener("keydown", (e) => {
    if (e.ctrlKey || e.metaKey || e.altKey || e.isComposing) return;
    if (e.key === " ") {
      const x = blockStartText(); if (!x || x.b.tagName === "LI") return;
      const t = x.text, h = /^(#{1,3})$/.exec(t);
      const act = h ? () => cmd("formatBlock", "h" + h[1].length) : /^[-*]$/.test(t) ? () => cmd("insertUnorderedList") : /^1[.)]$/.test(t) ? () => cmd("insertOrderedList") : t === ">" ? () => cmd("formatBlock", "blockquote") : null;
      if (!act) return;
      e.preventDefault(); eraseMarker(x); act(); txChanged();
    } else if (e.key === "Enter") {
      const x = blockStartText(); if (!x || x.text !== "---" || x.b.textContent !== "---") return;
      e.preventDefault(); eraseMarker(x); cmd("insertHorizontalRule"); txChanged();
    }
  });

  // ---------- raccourcis ----------
  txPaper.addEventListener("keydown", (e) => {
    const k = e.key.toLowerCase(), ctrl = e.ctrlKey || e.metaKey;
    if (!ctrl) return;
    const run = (f) => { e.preventDefault(); f(); txChanged(); };
    const dg = e.shiftKey && !e.altKey && window.PDMKeys ? PDMKeys.digit(e) : e.key; // Ctrl+Maj+7 / 8 : par la position de la touche (QWERTY : Maj+7 donne « & »)
    if (e.altKey && /^[0-3]$/.test(e.key)) run(() => cmd("formatBlock", e.key === "0" ? "p" : "h" + e.key)); // (Ctrl+Alt = AltGr sur Windows : on ne prend pas les chiffres par leur position, pour ne pas bloquer @ # { [ |…)
    else if (e.shiftKey && dg === "7") run(() => cmd("insertOrderedList"));
    else if (e.shiftKey && dg === "8") run(() => cmd("insertUnorderedList"));
    else if (e.shiftKey && k === "l") run(() => cmd("justifyLeft"));
    else if (e.shiftKey && k === "e") run(() => cmd("justifyCenter"));
    else if (e.shiftKey && k === "r") run(() => cmd("justifyRight"));
    else if (e.shiftKey && k === "j") run(() => cmd("justifyFull"));
    else if (!e.shiftKey && !e.altKey && k === "h") { e.preventDefault(); findReplace(); }
    else if (!e.shiftKey && !e.altKey && k === "m") { e.preventDefault(); insertFormula(); }
    else if (!e.shiftKey && !e.altKey && k === "k") { e.preventDefault(); [...txTools.querySelectorAll("button")].find((b) => b.title.startsWith("Insérer un lien"))?.click(); }
  });
})();
