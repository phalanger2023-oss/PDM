// Réglages en onglets (Apparence, Interface, Édition, Feuilles et formules) et libellés des outils.
// Les réglages d'apparence existants (thème, palette, couleurs…) sont gérés par app.js ; ici : l'organisation et les nouveaux réglages.
(function () {
  "use strict";
  const $s = (id) => document.getElementById(id);
  const LABELS = { select: "Sélection", highlight: "Surligner", draw: "Dessin", note: "Note", text: "Texte", shape: "Formes", erase: "Gomme", native: "Éditer PDF" };
  const IDLABELS = { mathBtn: "Formule", undo: "Annuler", redo: "Rétablir", zoomOut: "Zoom −", zoomIn: "Zoom +", fitWidth: "Largeur", thumbsBtn: "Pages", findBtn: "Chercher", quickBtn: "Saisie" };

  // Chaque outil de la barre du haut reçoit un libellé court (affiché si « Icônes + texte » est choisi)
  function tagLabels() {
    document.querySelectorAll('.modes input[name="mode"]').forEach((inp) => { const s = inp.nextElementSibling; if (s && LABELS[inp.value]) s.dataset.label = LABELS[inp.value]; });
    for (const [id, t] of Object.entries(IDLABELS)) { const b = $s(id); if (b) b.dataset.label = t; }
  }

  // ---- onglets ----
  const tabs = [...document.querySelectorAll("#settings .settab")], panes = [...document.querySelectorAll("#settings .setpane")];
  function showTab(name) {
    if (!panes.some((p) => p.dataset.pane === name)) name = "apparence";
    tabs.forEach((t) => { t.classList.toggle("on", t.dataset.tab === name); t.setAttribute("aria-selected", String(t.dataset.tab === name)); });
    panes.forEach((p) => { p.hidden = p.dataset.pane !== name; });
    try { localStorage.setItem("pdm.settingsTab", name); } catch (e) {}
  }
  tabs.forEach((t) => t.addEventListener("click", () => showTab(t.dataset.tab)));
  let last = "apparence"; try { last = localStorage.getItem("pdm.settingsTab") || last; } catch (e) {}
  showTab(last);

  // ---- nouveaux réglages ----
  const bind = (selector, attr, key, after) => document.querySelectorAll(selector).forEach((b) =>
    b.addEventListener("click", () => { let v = b.dataset[attr]; if (key === "labels") v = Number(v); prefs[key] = v; savePrefs(); applyPrefs(); if (after) after(); }));
  bind("#labelsSeg [data-labels]", "labels", "labels", () => { if (typeof setTopbarH === "function") setTimeout(setTopbarH, 50); });
  bind("#xmasSeg [data-xmas]", "xmas", "xmas");
  bind("#zoomOpenSeg [data-zoomopen]", "zoomopen", "zoomOpen");
  bind("#sheetBgSeg [data-sheetbg]", "sheetbg", "sheetBg");
  bind("#sheetModeSeg [data-sheetmode]", "sheetmode", "sheetMode");
  bind("#mathModeSeg [data-mathmode]", "mathmode", "mathMode");
  bind("#mathAlignSeg [data-mathalign]", "mathalign", "mathAlign");
  bind("#mathDigitsSeg [data-mathdigits]", "mathdigits", "mathDigits");
  bind("#kbSeg [data-kb]", "kb", "kbLayout");
  $s("mathSize").addEventListener("change", (e) => { prefs.mathSize = Math.min(Math.max(Number(e.target.value) || 18, 8), 72); savePrefs(); applyPrefs(); });

  // ---- texte par défaut (ne remplace pas les réglages enregistrés dans chaque document) ----
  (function () {
    const f = $s("tdFont"), src = $s("fFont"); if (!f || !src) return;
    f.innerHTML = src.innerHTML;
    const cur = () => ({ font: f.value, size: Math.min(Math.max(Number($s("tdSize").value) || 14, 4), 200), color: $s("tdColor").value });
    const save = (d) => { prefs.textDef = d; savePrefs(); applyPrefs(); if (typeof docMeta !== "undefined" && docMeta && !docMeta.tools && typeof applyDocTools === "function") applyDocTools(null); };
    [f, $s("tdSize"), $s("tdColor")].forEach((el) => el.addEventListener("change", () => save({ ...(prefs.textDef || {}), ...cur() })));
    $s("tdUse").addEventListener("click", () => { const d = typeof defaults !== "undefined" ? defaults : null; if (d) save({ font: d.font, size: d.size, color: d.color, align: d.align }); });
    $s("tdReset").addEventListener("click", () => save(null));
  })();

  const _apply = window.applyPrefs;
  window.applyPrefs = function () {
    _apply();
    document.body.classList.toggle("show-labels", Number(prefs.labels) === 1);
    const on = (sel, attr, val) => document.querySelectorAll(sel).forEach((b) => b.classList.toggle("active", b.dataset[attr] === String(val)));
    on("#labelsSeg [data-labels]", "labels", Number(prefs.labels) === 1 ? 1 : 0);
    on("#zoomOpenSeg [data-zoomopen]", "zoomopen", prefs.zoomOpen === "fit" ? "fit" : "last");
    on("#sheetBgSeg [data-sheetbg]", "sheetbg", ["lines", "grid"].includes(prefs.sheetBg) ? prefs.sheetBg : "blank");
    on("#sheetModeSeg [data-sheetmode]", "sheetmode", prefs.sheetMode === "side" ? "side" : "focus");
    if (typeof applySheetClasses === "function" && typeof pdfDoc !== "undefined" && pdfDoc && pages.length) applySheetClasses();
    on("#mathModeSeg [data-mathmode]", "mathmode", prefs.mathMode === "code" ? "code" : "visual");
    on("#mathAlignSeg [data-mathalign]", "mathalign", prefs.mathAlign === "off" ? "off" : "on");
    on("#mathDigitsSeg [data-mathdigits]", "mathdigits", prefs.mathDigits === "off" ? "off" : "on");
    on("#kbSeg [data-kb]", "kb", ["fr", "be", "qwerty"].includes(prefs.kbLayout) ? prefs.kbLayout : "auto");
    const ki = $s("kbInfo"); if (ki && window.PDMKeys) ki.textContent = prefs.kbLayout && prefs.kbLayout !== "auto" ? "— choisi : " + PDMKeys.label() : "— détecté : " + PDMKeys.label();
    if (document.activeElement !== $s("mathSize")) $s("mathSize").value = prefs.mathSize || 18;
    const td = prefs.textDef || {}, tf = $s("tdFont");
    if (tf && document.activeElement !== tf) tf.value = td.font || "helv";
    if (document.activeElement !== $s("tdSize")) $s("tdSize").value = td.size || 14;
    if (document.activeElement !== $s("tdColor")) $s("tdColor").value = /^#[0-9a-f]{6}$/i.test(td.color || "") ? td.color : "#000000";
  };

  // Zoom à l'ouverture : « Largeur de la fenêtre » ajuste chaque document ouvert
  const _open = window.openDoc;
  window.openDoc = async function (...args) {
    const r = await _open(...args);
    if (prefs.zoomOpen === "fit" && typeof pdfDoc !== "undefined" && pdfDoc && typeof fitWidthNow === "function") { try { await fitWidthNow(); } catch (e) {} }
    return r;
  };

  // « ? » (sur un clavier AZERTY : la touche « ? , » avec ou sans Maj) : liste des raccourcis, rangés par catégorie
  const isTyping = (t) => t && (t.isContentEditable || t.tagName === "TEXTAREA" || t.tagName === "SELECT" ||
    (t.tagName === "INPUT" && !["radio", "checkbox", "button", "range", "color", "file"].includes(t.type)) || !!t.closest?.("math-field, #mathEd"));
  window.addEventListener("keydown", (e) => {
    const q = window.PDMKeys ? PDMKeys.isHelpKey(e) : (e.key === "?" || e.code === "Comma");
    if (!q || e.ctrlKey || e.metaKey || e.altKey || e.repeat) return;
    if (isTyping(e.target) || document.querySelector(".dlg-back")) return;
    if (typeof toggleHelp === "function") { e.preventDefault(); e.stopPropagation(); toggleHelp(); }
  }, true);

  tagLabels();
  window.applyPrefs();
})();
