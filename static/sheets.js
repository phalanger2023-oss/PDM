// Feuilles de développement : des pages blanches (ou à lignes / carreaux) liées à une page du cours.
// Ce sont de vraies pages du PDF (donc annotables, imprimables, exportées l'une après l'autre) ; ce fichier gère leur affichage :
// vue « focus » (la feuille au centre, le cours estompé à gauche) ou « côte à côte » (cours à gauche, feuilles à droite).
// S'appuie sur app.js / nav.js (pages, docMeta, pageOp, goToPage, setZoom, notify...).

const sheetOf = (n) => (docMeta.sheets || []).find((s) => s.n === n) || null;
const isSheet = (n) => !!sheetOf(n);
const mainOf = (n) => sheetOf(n)?.parent ?? n;
const sheetsOf = (parent) => (docMeta.sheets || []).filter((s) => s.parent === parent).map((s) => s.n).sort((a, b) => a - b);
const BG_LABELS = { blank: "Blanche", lines: "Lignes", grid: "Carreaux" };

let sheetView = null;          // { parent, mode: "focus" | "side", prevScale } quand une feuille est affichée
let resumeSheetView = null;    // à rétablir après un rechargement du document (ajout d'une feuille, changement de fond…)
const sheetMode = () => (prefs.sheetMode === "side" ? "side" : "focus");
const sheetBgDefault = () => (BG_LABELS[prefs.sheetBg] ? prefs.sheetBg : "blank");

// ---------- Créer, changer le fond ----------
async function addSheet(parent, bg, mode) {
  parent = mainOf(parent);
  const group = [parent, ...sheetsOf(parent)], after = Math.max(...group);
  resumeSheetView = { parent, mode: mode || sheetView?.mode || sheetMode() };
  await pageOp("blank", [], 0, { after, parent, bg: bg || sheetBgDefault() });
}
async function setSheetBg(parent, bg) {
  const list = sheetsOf(parent); if (!list.length) return;
  resumeSheetView = sheetView ? { parent, mode: sheetView.mode } : null;
  await pageOp("sheet_bg", list, 0, { bg });
}

// ---------- Affichage ----------
// Hors vue feuille, chaque feuille se range DERRIÈRE sa page, décalée un peu vers la droite et en transparence (comme une feuille qui dépasse) ;
// un clic sur la partie qui dépasse (ou la touche S) l'ouvre dans la vue feuille. Plusieurs feuilles : chacune un cran plus loin.
function layoutInlineSheets() {
  const on = !sheetView && (docMeta.sheets || []).length > 0 && !document.body.classList.contains("phone") && innerWidth >= 900;
  document.body.classList.toggle("sheet-inline", on);
  let row = 0;
  pages.forEach((p, i) => {
    const n = i + 1;
    if (!on) { p.div.style.gridRow = p.div.style.gridColumn = ""; p.div.style.removeProperty("--k"); p.div.classList.remove("sh-peek"); return; }
    if (isSheet(n)) {
      p.div.style.gridRow = String(row); p.div.style.gridColumn = "1";
      p.div.style.setProperty("--k", String(1 + Math.max(0, sheetsOf(mainOf(n)).indexOf(n))));
      p.div.classList.add("sh-peek");
    } else { row++; p.div.style.gridRow = String(row); p.div.style.gridColumn = "1"; p.div.classList.remove("sh-peek"); }
  });
}
viewer.addEventListener("click", (e) => { // la partie visible d'une feuille rangée derrière sa page : un clic l'ouvre
  const d = e.target.closest?.(".page.sh-peek"); if (!d) return;
  const n = pages.findIndex((p) => p.div === d) + 1; if (n) sheetNav(n);
});
// Panneau des pages (P) : la miniature d'une feuille se place à côté de celle de sa page, pas en dessous
function layoutThumbRows() {
  const box = document.getElementById("thumbs"); if (!box) return;
  const ws = [...box.querySelectorAll(".thumbw")], on = (docMeta.sheets || []).length > 0 && !document.body.classList.contains("phone");
  box.classList.toggle("thumbs-rows", on);
  for (const w of ws) w.style.width = "";
  box.querySelectorAll(".thumbgap").forEach((g) => g.classList.remove("in-row"));
  if (!on) return;
  for (const w of ws) {
    const n = Number(w.dataset.n); if (isSheet(n)) continue;
    const sh = sheetsOf(n); if (!sh.length) continue;
    const pct = 100 / (1 + sh.length);
    for (const m of [n, ...sh]) { const x = box.querySelector(`.thumbw[data-n="${m}"]`); if (x) x.style.width = pct + "%"; }
    for (const m of [n, ...sh.slice(0, -1)]) box.querySelector(`.thumbgap[data-after="${m}"]`)?.classList.add("in-row"); // pas de « + » entre une page et sa feuille
  }
}
function applySheetClasses() {
  layoutInlineSheets();
  layoutThumbRows();
  document.body.classList.toggle("sheet-mode", !!sheetView);
  document.body.classList.toggle("sheet-focus", sheetView?.mode === "focus");
  document.body.classList.toggle("sheet-side", sheetView?.mode === "side");
  pages.forEach((p, i) => {
    const n = i + 1, par = sheetView ? sheetView.parent : null, mine = sheetView && (n === par || sheetOf(n)?.parent === par);
    p.div.classList.toggle("sh-parent", !!sheetView && n === par);
    p.div.classList.toggle("sh-sheet", !!sheetView && n !== par && !!mine);
    p.div.classList.toggle("sh-hide", !!sheetView && !mine);
  });
  paintSheetBar();
  document.querySelectorAll(".thumbw").forEach((w) => w.classList.toggle("in-view", !!sheetView && (Number(w.dataset.n) === sheetView.parent || mainOf(Number(w.dataset.n)) === sheetView.parent)));
}

async function enterSheetView(parent, mode) {
  parent = mainOf(parent);
  if (!sheetsOf(parent).length) return;
  mode = mode || sheetView?.mode || sheetMode();
  const prevScale = sheetView?.prevScale ?? SCALE;
  sheetView = { parent, mode, prevScale };
  prefs.sheetMode = mode; savePrefs();
  applySheetClasses();
  if (mode === "side") await fitSideBySide(); else if (SCALE !== prevScale) await setZoom(prevScale);
  applySheetClasses();
  window.scrollTo(0, 0);
  updateVisible();
  curPage = sheetsOf(parent)[0]; markThumb();
}
async function fitSideBySide() { // les deux pages côte à côte doivent tenir à l'écran
  const p = await pdfDoc.getPage(clamp(sheetView.parent, 1, pdfDoc.numPages)), w = p.getViewport({ scale: 1 }).width;
  const avail = innerWidth - (parseFloat(getComputedStyle(viewer).marginLeft) || 0) - 70;
  const target = clamp(avail / (2 * w), 0.5, 3);
  if (Math.abs(target - SCALE) > 0.01) await setZoom(target);
}
async function exitSheetView(goto) {
  if (!sheetView) return;
  const prev = sheetView.prevScale, was = sheetView;
  sheetView = null;
  applySheetClasses();
  if (SCALE !== prev) await setZoom(prev);
  applySheetClasses();
  if (goto) { pages[goto - 1]?.div.scrollIntoView({ block: "start" }); updateVisible(); setTimeout(updatePager, 60); }
  else { pages[was.parent - 1]?.div.scrollIntoView({ block: "start" }); updateVisible(); }
}
async function setSheetMode(mode) {
  if (!sheetView) { prefs.sheetMode = mode; savePrefs(); return; }
  await enterSheetView(sheetView.parent, mode);
}

// Appelé par goToPage (nav.js) : une feuille s'ouvre dans la vue feuille ; une page du cours ramène aux pages de base
function sheetNav(n) {
  if (isSheet(n)) {
    const par = mainOf(n);
    const go = () => { pages[n - 1]?.div.scrollIntoView({ block: "start" }); updateVisible(); };
    if (!sheetView || sheetView.parent !== par) enterSheetView(par).then(go); else go();
    return true;
  }
  if (sheetView) { exitSheetView(n); return true; }
  return false;
}

// Touche S : crée la feuille de la page affichée, ou bascule entre les feuilles et le cours. Maj+S : focus ↔ côte à côte.
function sheetKey(shift) {
  if (!pdfDoc) return;
  if (shift) { setSheetMode(sheetMode() === "focus" ? "side" : "focus"); return; }
  const par = mainOf(curPage), has = sheetsOf(par).length > 0;
  if (sheetView) exitSheetView(sheetView.parent);
  else if (has) enterSheetView(par);
  else addSheet(par);
}
document.addEventListener("keydown", (e) => {
  const typing = /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName) || e.target.isContentEditable;
  if (typing || e.ctrlKey || e.metaKey || e.altKey || e.key.toLowerCase() !== "s" || document.body.dataset.view !== "doc") return;
  e.preventDefault(); sheetKey(e.shiftKey);
});

// ---------- Barre en bas : retour au cours, fond, ajouter, mode ----------
let sheetBar = null;
function ensureSheetBar() {
  if (sheetBar) return sheetBar;
  const b = el("div", "sheetbar"); b.id = "sheetBar"; b.hidden = true; b.setAttribute("role", "toolbar"); b.setAttribute("aria-label", "Feuilles de développement");
  const btn = (cls, icon, txt, title, fn, id) => {
    const x = el("button", "sbtn " + cls); x.type = "button"; x.title = title; if (id) x.id = id;
    x.innerHTML = `<svg class="ic"><use href="#i-${icon}"/></svg>`; if (txt) { const s = document.createElement("span"); s.textContent = txt; x.append(s); }
    x.addEventListener("click", fn); return x;
  };
  const lab = el("span", "sheetlabel"); lab.id = "sheetLabel";
  const bgs = el("div", "modes sheetbgs");
  Object.entries(BG_LABELS).forEach(([k, t]) => { const x = el("button", "seg-btn"); x.type = "button"; x.dataset.bg = k; x.textContent = t; x.title = "Fond des feuilles : " + t.toLowerCase(); x.addEventListener("click", () => setSheetBg(sheetView.parent, k)); bgs.append(x); });
  b.append(
    btn("", "chev-left", "Cours", "Revenir aux pages du cours (S)", () => exitSheetView(sheetView.parent), "sbExit"),
    lab, bgs,
    btn("", "plus", "Feuille", "Ajouter une feuille pour cette page", () => addSheet(sheetView.parent), "sbAdd"),
    btn("", "columns", "", "Basculer : feuille au centre / cours et feuille côte à côte (Maj+S)", () => setSheetMode(sheetView.mode === "focus" ? "side" : "focus"), "sbMode"),
  );
  document.body.append(b);
  return (sheetBar = b);
}
function paintSheetBar() {
  const b = ensureSheetBar();
  b.hidden = !sheetView;
  if (!sheetView) return;
  const list = sheetsOf(sheetView.parent), bg = sheetOf(list[0])?.bg;
  $("sheetLabel").textContent = `Page ${pageLabel(sheetView.parent)} · ${list.length} feuille${list.length > 1 ? "s" : ""}`;
  b.querySelectorAll(".seg-btn").forEach((x) => x.classList.toggle("active", x.dataset.bg === bg));
  $("sbMode").classList.toggle("on", sheetView.mode === "side");
  $("sbMode").title = sheetView.mode === "side" ? "Passer en vue feuille seule, cours estompé (Maj+S)" : "Passer en vue côte à côte (Maj+S)";
}

// ---------- Miniatures : les feuilles sont en retrait sous leur page ----------
function decorateSheetThumbs() {
  document.querySelectorAll(".thumbw").forEach((w) => {
    const n = Number(w.dataset.n), s = sheetOf(n);
    w.classList.toggle("sheet", !!s);
    const span = w.querySelector(".thumb span");
    if (s && span) { span.textContent = `feuille ${pageLabel(s.parent)}.${sheetsOf(s.parent).indexOf(n) + 1}`; w.querySelector(".thumb").title = "Feuille de développement de la page " + pageLabel(s.parent); }
  });
  const sb = $("sheetBtn"); if (sb) sb.classList.toggle("on", !!sheetView);
}

// Menu clic droit d'une miniature : ajouter une feuille (3 fonds), changer le fond, voir avec le cours
function addSheetMenuItems(list, n, item, sep) {
  if (list.length !== 1) return;
  if (isSheet(n)) {
    const par = mainOf(n);
    item("sheet", "Voir avec le cours", () => enterSheetView(par));
    Object.entries(BG_LABELS).forEach(([k, t]) => item("sheet", "Fond de la feuille : " + t.toLowerCase(), () => setSheetBg(par, k)));
  } else {
    Object.entries(BG_LABELS).forEach(([k, t]) => item("sheet", "Ajouter une feuille " + t.toLowerCase(), () => addSheet(n, k)));
    if (sheetsOf(n).length) item("sheet", "Voir les feuilles", () => enterSheetView(n));
  }
  sep();
}

// ---------- Cycle de vie ----------
function onSheetsMeta() { // les réglages du document sont chargés : on rétablit la vue d'avant un rechargement
  decorateSheetThumbs();
  layoutInlineSheets();
  if (resumeSheetView) { const r = resumeSheetView; resumeSheetView = null; if (sheetsOf(r.parent).length) enterSheetView(r.parent, r.mode); }
}
function onSheetsClosed() {
  sheetView = null;
  document.body.classList.remove("sheet-mode", "sheet-focus", "sheet-side");
  if (sheetBar) sheetBar.hidden = true;
}
