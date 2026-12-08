// Formules mathématiques et chimiques (touche M).
// Une formule est une zone de texte « math » : son texte est le code LaTeX (donc déplacement, taille, plans,
// copier-coller, annuler, numérotation des pages… marchent comme pour toute zone). Elle s'affiche en vectoriel
// (MathJax, avec \ce{} pour la chimie) et part dans le PDF en vectoriel aussi.
// Deux façons de la saisir, au choix à tout moment : « Visuel » (MathLive : raccourcis façon calculatrice,
// gabarits à compléter, clavier virtuel) ou « Code » (LaTeX avec aperçu en direct). Même contenu des deux côtés.
(function () {
  "use strict";
  const EX = 0.4306;                       // 1 « ex » MathJax en fraction de la taille de police
  const cache = new Map();                 // latex|couleur → { svg, w, h } (en unités de la zone : points à taille 1)
  let mjPromise = null, mlPromise = null;

  // ---------- chargement à la demande (2 Mo + 0,8 Mo : seulement si on s'en sert) ----------
  function loadMathJax() {
    if (mjPromise) return mjPromise;
    window.MathJax = {
      loader: { load: ["[tex]/mhchem", "[tex]/ams", "[tex]/cancel", "[tex]/boldsymbol", "[tex]/physics"] },
      tex: { packages: { "[+]": ["mhchem", "ams", "cancel", "boldsymbol", "physics"] }, formatError: (_j, err) => { throw err; } },
      svg: { fontCache: "none" },          // chaque formule est un SVG autonome (copiable dans le PDF)
      startup: { typeset: false },
    };
    mjPromise = new Promise((res, rej) => {
      const s = document.createElement("script");
      s.src = "/static/vendor/mathjax/tex-svg-full.js";
      s.onload = () => window.MathJax.startup.promise.then(() => res(window.MathJax), rej);
      s.onerror = () => { mjPromise = null; rej(new Error("MathJax indisponible")); };
      document.head.appendChild(s);
    });
    return mjPromise;
  }
  function loadMathLive() {
    if (mlPromise) return mlPromise;
    mlPromise = import("/static/vendor/mathlive/mathlive.min.mjs").then((m) => {
      const MF = m.MathfieldElement;
      MF.fontsDirectory = "/static/vendor/mathlive/fonts";
      MF.soundsDirectory = null; MF.plonkSound = null; MF.keypressSound = null;
      return m;
    }).catch((e) => { mlPromise = null; throw e; });
    return mlPromise;
  }

  // ---------- rendu d'un code LaTeX → SVG autonome aux dimensions en points ----------
  // Renvoie { svg, w, h } où w, h sont en points pour une taille de 1 pt (à multiplier par la taille de la zone).
  async function render(latex, color) {
    const key = latex + "\u0000" + color;
    if (cache.has(key)) return cache.get(key);
    const MJ = await loadMathJax();
    const node = await MJ.tex2svgPromise(latex, { display: true });
    const svg = node.querySelector("svg");
    const wEx = parseFloat(svg.getAttribute("width")), hEx = parseFloat(svg.getAttribute("height"));
    const out = { svg: null, w: wEx * EX, h: hEx * EX, el: svg };
    out.svg = svg.outerHTML;
    cache.set(key, out);
    if (cache.size > 300) cache.delete(cache.keys().next().value);
    return out;
  }
  function sizedSvg(r, size, color) { // copie prête à l'emploi : taille en points, couleur réelle
    let s = r.svg.replace(/currentColor/g, color || "#000000");
    const w = (r.w * size).toFixed(3), h = (r.h * size).toFixed(3);
    s = s.replace(/<svg([^>]*?)\swidth="[^"]*"/, `<svg$1 width="${w}pt"`).replace(/(<svg[^>]*?)\sheight="[^"]*"/, `$1 height="${h}pt"`);
    s = s.replace(/style="[^"]*"/, "");        // vertical-align… : inutile hors de la page
    if (!/xmlns=/.test(s.slice(0, 200))) s = s.replace("<svg", '<svg xmlns="http://www.w3.org/2000/svg"');
    return s;
  }
  const latexOf = (tb) => plainOf(tb.paras || []);
  const setLatex = (tb, latex) => { tb.paras = latex.split("\n").map((l) => (l ? [{ t: l }] : [])); };

  // ---------- affichage dans la page ----------
  function paintBox(tb) {
    const box = boxEls.get(tb);
    if (!box || !tb.math) return;
    let view = box.querySelector(".mathview");
    if (!view) { view = document.createElement("div"); view.className = "mathview"; box.insertBefore(view, box.firstChild); }
    box.classList.add("math");
    const latex = latexOf(tb).trim();
    if (!latex) { view.textContent = "formule vide"; view.classList.add("empty"); return; }
    render(latex, tb.color).then((r) => {
      if (boxEls.get(tb) !== box) return;
      view.classList.remove("empty", "bad");
      view.innerHTML = r.svg;
      const sv = view.firstChild;
      sv.removeAttribute("style");
      sv.setAttribute("width", (r.w * tb.size * SCALE).toFixed(2) + "px");
      sv.setAttribute("height", (r.h * tb.size * SCALE).toFixed(2) + "px");
      sv.style.color = tb.color;
      fitBox(tb);
    }).catch(() => { view.classList.add("bad"); view.textContent = "Formule invalide : " + latex.slice(0, 60); fitBox(tb); });
  }

  // On se branche sur les fonctions de l'application (elles sont globales)
  const _buildBox = window.buildBox;
  window.buildBox = function (tb, idle) {
    _buildBox(tb, idle);
    if (tb.math) {
      const box = boxEls.get(tb);
      if (box) { box.classList.add("math"); tb.autow = true; paintBox(tb); }
    }
  };
  const _styleBox = window.styleBox;
  window.styleBox = function (tb) { _styleBox(tb); if (tb.math) paintBox(tb); };
  const _enterEdit = window.enterEdit;
  window.enterEdit = function (tb, cx, cy) { if (tb && tb.math) openEditor(tb); else _enterEdit(tb, cx, cy); };
  const _payload = window.payload;
  window.payload = function () { // les formules partent avec leur dessin vectoriel : le serveur n'a pas à les recalculer
    const p = _payload();
    p.textboxes = p.textboxes.map((t) => {
      if (!t.math) return t;
      const r = cache.get(plainOf(t.paras || []).trim() + "\u0000" + t.color);
      return r ? { ...t, svg: sizedSvg(r, t.size, t.color) } : t;
    });
    return p;
  };
  // Avant d'envoyer au serveur, on s'assure que chaque formule est rendue (même celles jamais affichées)
  async function ensureRendered() {
    const todo = textboxes.filter((t) => t.math && plainOf(t.paras || []).trim());
    await Promise.all(todo.map((t) => render(plainOf(t.paras).trim(), t.color).catch(() => null)));
  }
  window.mathEnsureRendered = ensureRendered;

  // ---------- feuilles parallèles : les formules s'enchaînent comme une liste (pas besoin de les placer) ----------
  const onSheet = (n) => typeof isSheet === "function" && isSheet(n);
  const FLOW_GAP = 0.5; // espace entre deux formules, en fois la taille
  /** Où poser la prochaine formule d'une feuille : sous la dernière (même départ à gauche) ; sur la feuille suivante si celle-ci est pleine. */
  function flowPlace(page, size) {
    const h = size * 1.6, ph = () => (pages[page - 1]?.div.offsetHeight || 800) / SCALE;
    const mine = (p) => textboxes.filter((t) => t.page === p && t.math);
    const list = mine(page).sort((a, b) => a.y1 - b.y1), last = list[list.length - 1];
    let x = last ? last.x0 : 56, y = last ? last.y1 + size * FLOW_GAP : 56;
    if (y + h > ph() - 30) {
      const sib = sheetsOf(mainOf(page)), nxt = sib[sib.indexOf(page) + 1];
      if (nxt) { const l2 = mine(nxt).sort((a, b) => a.y1 - b.y1), e = l2[l2.length - 1]; return { page: nxt, x: e ? e.x0 : 56, y: e ? e.y1 + size * FLOW_GAP : 56 }; }
      if (typeof notify === "function") notify("La feuille est pleine : ajoutez-en une (touche S)", "ok", 4000);
    }
    return { page, x, y };
  }
  /** Une formule qui grandit repousse vers le bas celles qui la suivent, pour qu'elles ne se chevauchent jamais. */
  function pushDown(tb) {
    if (!onSheet(tb.page) || !textboxes.includes(tb)) return;
    let minY = tb.y1 + tb.size * FLOW_GAP, moved = false;
    for (const t of textboxes.filter((t) => t.page === tb.page && t.math && t !== tb && t.y0 >= tb.y0).sort((a, b) => a.y0 - b.y0)) {
      if (t.y0 < minY) { const d = minY - t.y0; t.y0 += d; t.y1 += d; moved = true; }
      minY = t.y1 + t.size * FLOW_GAP;
    }
    if (moved) { markDirty(); redraw(); }
  }

  // ---------- création ----------
  function newFormula() {
    if (typeof inDoc === "function" && !inDoc()) return;
    const cur = ptrAt ? ptrAt.page : Math.min(Math.max(typeof curPage === "number" ? curPage : 1, 1), pages.length);
    const top = ptrAt ? ptrAt.y : Math.max(0, (window.scrollY - pages[cur - 1].div.offsetTop) / SCALE) + 80;
    const left = ptrAt ? ptrAt.x : 80;
    const size = Math.min(Math.max(Number(prefs.mathSize) || 18, 8), 72);
    const fp = onSheet(cur) ? flowPlace(cur, size) : null;
    const tb = { page: fp ? fp.page : cur, x0: fp ? fp.x : left, y0: fp ? fp.y : top, x1: (fp ? fp.x : left) + 60, y1: (fp ? fp.y : top) + size * 1.6, paras: [[]], ...defaults, size, fill: null, border: false, rot: 0, z: nextZ(), math: true, autow: true };
    textboxes.push(tb); selected = tb; markDirty(); redraw();
    openEditor(tb, true);
  }

  // ---------- gabarits ----------
  const PALETTE = {
    // Étiquettes : « ^{…} » = exposant, « _{…} » = indice (affichés en vrai exposant / indice dans le menu). Des symboles et des structures, pas des formules toutes faites.
    "Base": [
      ["a⁄b", "\\frac{#?}{#?}"], ["x^{2}", "#?^{2}"], ["x^{3}", "#?^{3}"], ["x^{n}", "#?^{#?}"], ["x_{n}", "#?_{#?}"], ["x^{-1}", "#?^{-1}"], ["e^{x}", "e^{#?}"], ["10^{n}", "10^{#?}"],
      ["√", "\\sqrt{#?}"], ["ⁿ√", "\\sqrt[#?]{#?}"], ["( )", "\\left(#?\\right)"], ["| |", "\\left|#?\\right|"], ["±", "\\pm "], ["×", "\\times "], ["÷", "\\div "], ["·", "\\cdot "],
      ["≤", "\\le "], ["≥", "\\ge "], ["≠", "\\ne "], ["≈", "\\approx "], ["∞", "\\infty "], ["°", "^{\\circ}"], ["%", "\\%"], ["Texte", "\\text{#?}"], ["x̄", "\\overline{x}"],
      ["π", "\\pi "], ["α", "\\alpha "], ["β", "\\beta "], ["γ", "\\gamma "], ["θ", "\\theta "], ["λ", "\\lambda "], ["µ", "\\mu "], ["σ", "\\sigma "], ["φ", "\\varphi "], ["ω", "\\omega "], ["Δ", "\\Delta "], ["Σ", "\\Sigma "], ["Ω", "\\Omega "],
    ],
    "Analyse": [
      ["lim", "\\lim_{#? \\to #?} #?"], ["∑", "\\sum_{#?}^{#?} #?"], ["∏", "\\prod_{#?}^{#?} #?"], ["∫", "\\int #? \\,d#?"], ["∫_{a}^{b}", "\\int_{#?}^{#?} #? \\,d#?"], ["∬", "\\iint "], ["∮", "\\oint "],
      ["f′", "f'(#?)"], ["d/dx", "\\frac{d#?}{d#?}"], ["∂/∂x", "\\frac{\\partial #?}{\\partial #?}"], ["∇", "\\nabla "], ["sin", "\\sin\\left(#?\\right)"], ["cos", "\\cos\\left(#?\\right)"],
      ["tan", "\\tan\\left(#?\\right)"], ["ln", "\\ln\\left(#?\\right)"], ["log", "\\log_{#?}\\left(#?\\right)"], ["→", "\\to "], ["∈", "\\in "], ["∉", "\\notin "],
      ["ℝ", "\\mathbb{R}"], ["ℕ", "\\mathbb{N}"], ["ℤ", "\\mathbb{Z}"], ["ℚ", "\\mathbb{Q}"], ["ℂ", "\\mathbb{C}"], ["[ a ; b ]", "\\left[#? ; #?\\right]"], ["]−∞ ; a[", "\\left]-\\infty ; #?\\right["],
    ],
    "Algèbre": [
      ["Système", "\\begin{cases} #? \\\\ #? \\end{cases}"], ["Matrice 2×2", "\\begin{pmatrix} #? & #? \\\\ #? & #? \\end{pmatrix}"], ["Matrice 3×3", "\\begin{pmatrix} #? & #? & #? \\\\ #? & #? & #? \\\\ #? & #? & #? \\end{pmatrix}"],
      ["Déterminant", "\\begin{vmatrix} #? & #? \\\\ #? & #? \\end{vmatrix}"], ["Aligné sur =", "\\begin{aligned} #? &= #? \\\\ &= #? \\end{aligned}"], ["Vecteur", "\\vec{#?}"], ["Vecteur col.", "\\begin{pmatrix} #? \\\\ #? \\end{pmatrix}"],
      ["Binôme", "\\binom{#?}{#?}"], ["⇒", "\\Rightarrow "], ["⇔", "\\Leftrightarrow "], ["⟹", "\\implies "], ["∀", "\\forall "], ["∃", "\\exists "], ["∪", "\\cup "], ["∩", "\\cap "], ["⊂", "\\subset "], ["∅", "\\emptyset "],
      ["barré", "\\cancel{#?}"], ["accolade ⏞", "\\overbrace{#?}^{#?}"], ["Δ", "\\Delta "], ["∴", "\\therefore "],
    ],
    "Géométrie": [
      ["AB⃗", "\\overrightarrow{#?}"], ["Segment", "\\overline{#?}"], ["Angle", "\\widehat{#?}"], ["∠", "\\angle "], ["∥", "\\parallel "], ["⊥", "\\perp "], ["△", "\\triangle "], ["≅", "\\cong "], ["∼", "\\sim "],
      ["u⃗·v⃗", "\\vec{u} \\cdot \\vec{v}"], ["Norme ‖u⃗‖", "\\left\\lVert \\vec{#?} \\right\\rVert"], ["°", "^{\\circ}"], ["′", "^{\\prime}"], ["″", "^{\\prime\\prime}"],
      ["Cercle 𝒞", "\\mathcal{C}"], ["Aire 𝒜", "\\mathcal{A}"], ["Droite (d)", "(d)"], ["Demi-droite", "[#?)"],
    ],
    "Physique": [
      ["Unité", "\\,\\mathrm{#?}"], ["m·s^{-1}", "\\,\\mathrm{m \\cdot s^{-1}}"], ["m·s^{-2}", "\\,\\mathrm{m \\cdot s^{-2}}"], ["N", "\\,\\mathrm{N}"], ["J", "\\,\\mathrm{J}"], ["W", "\\,\\mathrm{W}"], ["V", "\\,\\mathrm{V}"], ["A", "\\,\\mathrm{A}"], ["Ω", "\\,\\Omega"], ["Hz", "\\,\\mathrm{Hz}"], ["kg", "\\,\\mathrm{kg}"], ["°C", "\\,^{\\circ}\\mathrm{C}"],
      ["F⃗", "\\vec{F}"], ["v⃗", "\\vec{v}"], ["a⃗", "\\vec{a}"], ["Σ", "\\sum "], ["Δ", "\\Delta #?"], ["×10^{n}", "\\times 10^{#?}"], ["ρ", "\\rho "], ["ε", "\\varepsilon "], ["λ", "\\lambda "], ["τ", "\\tau "],
      ["X_{i}", "#?_{\\mathrm{#?}}"], ["∝", "\\propto "],
    ],
    "Chimie": [
      ["Réaction →", "\\ce{#? -> #?}"], ["Équilibre ⇌", "\\ce{#? <=> #?}"], ["Indice ₙ", "\\ce{#?_{#?}}"], ["Ion +", "\\ce{#?^{+}}"], ["Ion −", "\\ce{#?^{-}}"], ["Ion n+", "\\ce{#?^{#?+}}"], ["Ion n−", "\\ce{#?^{#?-}}"],
      ["Précipité ↓", "\\ce{#? v}"], ["Gaz ↑", "\\ce{#? ^}"], ["[ ] concentration", "[\\ce{#?}]"], ["mol·L^{-1}", "\\,\\mathrm{mol \\cdot L^{-1}}"], ["mol", "\\,\\mathrm{mol}"], ["g·mol^{-1}", "\\,\\mathrm{g \\cdot mol^{-1}}"],
      ["(aq)", "_{(aq)}"], ["(s)", "_{(s)}"], ["(l)", "_{(l)}"], ["(g)", "_{(g)}"], ["Molécule", "\\ce{#?}"], ["pH", "\\mathrm{pH}"],
    ],
  };

  // ---------- alignement des formules enchaînées (Maj+Entrée) : le premier « = » de chacune sous celui de la précédente ----------
  const chainOf = new WeakMap(); // formule → celle qui la précède dans l'enchaînement
  /** Distance (en points de page) entre le bord gauche d'une formule et son premier « = » de premier niveau ; null s'il n'y en a pas. */
  function eqOffset(r, size) {
    const sv = r.el, vb = sv && sv.viewBox && sv.viewBox.baseVal; if (!vb || !vb.width) return null;
    for (const u of sv.querySelectorAll('path[data-c="3D"], use[data-c="3D"]')) {
      let x = 0, ok = true, g = u.parentElement;
      if (!g || g.parentElement?.getAttribute("data-mml-node") !== "math") continue; // seulement le « = » du niveau principal
      for (let n = u; n && n !== sv; n = n.parentElement) {
        const t = n.getAttribute && n.getAttribute("transform"); if (!t) continue;
        const m = /translate\(\s*([-\d.e]+)/.exec(t); if (m) x += parseFloat(m[1]);
        if (/scale\(/.test(t) && !/scale\(1,\s*-1\)/.test(t)) ok = false;
      }
      if (ok) return (x / vb.width) * r.w * size;
    }
    return null;
  }
  async function alignChained(tb) {
    const prev = chainOf.get(tb);
    if (!prev || prefs.mathAlign === "off" || !textboxes.includes(prev) || prev.page !== tb.page) return;
    const a = latexOf(prev).trim(), b = latexOf(tb).trim(); if (!a || !b) return;
    try {
      const [ra, rb] = await Promise.all([render(a, prev.color), render(b, tb.color)]);
      const ea = eqOffset(ra, prev.size), eb = eqOffset(rb, tb.size); if (ea == null || eb == null) return;
      const dx = prev.x0 + ea - (tb.x0 + eb); if (Math.abs(dx) < 0.3) return;
      const moved = [tb]; // si la nouvelle sortirait de la page à gauche, c'est toute la suite des formules déjà alignées qui se décale vers la droite
      const need = dx < 0 ? 6 - (tb.x0 + dx) : 0;
      if (need > 0) { for (let p = prev; p && textboxes.includes(p) && !moved.includes(p); p = chainOf.get(p)) moved.push(p); }
      const pw = pages[tb.page - 1]?.div ? pages[tb.page - 1].div.offsetWidth / SCALE : Infinity;
      const shift = Math.max(need, 0);
      if (moved.some((t) => t.x1 + shift + (t === tb ? dx : 0) > pw - 4)) return;
      for (const t of moved) { const d = (t === tb ? dx : 0) + shift; t.x0 += d; t.x1 += d; }
      markDirty(); redraw();
    } catch (e) {}
  }

  // ---------- formules récentes (mémorisées sur cet appareil) ----------
  const RECENT_KEY = "pdm.mathRecent";
  const recents = () => { try { return JSON.parse(localStorage.getItem(RECENT_KEY) || "[]").filter((s) => typeof s === "string").slice(0, 14); } catch (e) { return []; } };
  function rememberRecent(latex) {
    latex = (latex || "").trim(); if (!latex || latex.length > 400) return;
    try { localStorage.setItem(RECENT_KEY, JSON.stringify([latex, ...recents().filter((x) => x !== latex)].slice(0, 14))); } catch (e) {}
  }

  // ---------- mes gabarits : formules gardées par l'utilisateur (clic droit sur un gabarit pour le retirer) ----------
  const MINE_KEY = "pdm.mathMine";
  const mine = () => { try { return JSON.parse(localStorage.getItem(MINE_KEY) || "[]").filter((s) => typeof s === "string").slice(0, 60); } catch (e) { return []; } };
  const saveMine = (a) => { try { localStorage.setItem(MINE_KEY, JSON.stringify(a.slice(0, 60))); } catch (e) {} };
  function keepCurrent() {
    if (!cur) return;
    const l = unwrapLines(currentLatex()).trim(); if (!l || l.length > 400) return;
    const a = mine(), had = a.includes(l); saveMine(had ? a.filter((x) => x !== l) : [l, ...a]);
    syncStar(); if (ed.palCat === "Mes gabarits") showCat("Mes gabarits");
  }
  function syncStar() { if (!cur || !ed.star) return; const on = mine().includes(unwrapLines(currentLatex()).trim()); ed.star.textContent = on ? "★" : "☆"; ed.star.classList.toggle("on", on); }

  // ---------- chiffres sans Maj (clavier AZERTY) : la rangée des chiffres donne 1 2 3… sans Maj et & é " ' ( - è _ ç à avec Maj ----------
  const AZ_ROW = { Digit1: "&", Digit2: "é", Digit3: '"', Digit4: "'", Digit5: "(", Digit6: "-", Digit7: "è", Digit8: "_", Digit9: "ç", Digit0: "à" };
  const keyDigit = (e) => { const c = /^(?:Digit|Numpad)([0-9])$/.exec(e.code || ""); return c ? c[1] : /^[0-9]$/.test(e.key) ? e.key : ""; };
  /** Renvoie le caractère à saisir à la place de la touche, ou null si on laisse faire le clavier. */
  function azertyChar(e) {
    if (prefs.mathDigits === "off" || e.ctrlKey || e.altKey || e.metaKey || e.isComposing) return null;
    const sp = AZ_ROW[e.code]; if (!sp) return null;
    if (!e.shiftKey && e.key === sp) return e.code.slice(5);          // touche seule → le chiffre
    if (e.shiftKey && /^[0-9]$/.test(e.key)) return sp;               // Maj + touche → le caractère spécial
    return null;
  }
  /** Le curseur est-il dans un exposant ou un indice ? (accès au modèle interne de MathLive ; sans danger si indisponible) */
  function inScript(mf) { try { const b = mf._mathfield.model.at(mf.position)?.parentBranch; return b === "superscript" || b === "subscript"; } catch (e) { return false; } }
  function typeInto(mf, ch) { try { mf.executeCommand(["typedText", ch]); } catch (err) { mf.insert(ch); } }

  /** Étiquette d'un gabarit : « x^{2} » devient x avec un vrai exposant, « x_{n} » un vrai indice (les menus de l'utilisateur restent en texte brut). */
  function chipLabel(b, label, cat) {
    if (cat === "Récentes" || cat === "Mes gabarits" || !/[\^_]\{/.test(label)) { b.textContent = label; return; }
    for (const part of label.split(/([\^_]\{[^}]*\})/)) {
      if (!part) continue;
      const mm = /^([\^_])\{([^}]*)\}$/.exec(part);
      if (mm) { const s = document.createElement(mm[1] === "^" ? "sup" : "sub"); s.textContent = mm[2]; b.appendChild(s); } else b.appendChild(document.createTextNode(part));
    }
  }

  // ---------- éditeur ----------
  let ed = null;       // éléments de l'éditeur
  let cur = null;      // { tb, mode, mf }
  let renderTimer = 0;

  function buildEditor() {
    if (ed) return ed;
    const root = document.createElement("div");
    root.id = "mathEd"; root.hidden = true; root.setAttribute("role", "dialog"); root.setAttribute("aria-label", "Éditeur de formule");
    root.innerHTML = `
      <div class="me-head">
        <div class="me-tabs" role="tablist">
          <button type="button" class="me-tab" data-mode="visual" role="tab" title="Saisie visuelle : raccourcis façon calculatrice, champs à compléter (Ctrl+E)">Visuel</button>
          <button type="button" class="me-tab" data-mode="code" role="tab" title="Code LaTeX avec aperçu en direct (Ctrl+E)">Code</button>
        </div>
        <span class="me-hint">Ctrl+Entrée : terminer · Maj+Entrée : suivante · Espace : sortir d'un exposant</span>
        <button type="button" class="me-star" title="Garder cette formule dans « Mes gabarits » (Ctrl+Maj+S)" aria-label="Garder la formule">☆</button>
        <button type="button" class="me-kb" title="Clavier virtuel de symboles" aria-label="Clavier virtuel">⌨</button>
        <button type="button" class="me-close" title="Terminer (Échap)" aria-label="Terminer">✓</button>
      </div>
      <div class="me-body">
        <div class="me-visual"></div>
        <textarea class="me-code" spellcheck="false" autocomplete="off" autocapitalize="off" placeholder="Code LaTeX, ex. \\frac{a}{b}  —  chimie : \\ce{H2O}"></textarea>
        <div class="me-preview" aria-live="polite"></div>
      </div>
      <div class="me-pal">
        <div class="me-cats"></div>
        <div class="me-chips"></div>
      </div>`;
    document.body.appendChild(root);
    const q = (s) => root.querySelector(s);
    ed = { star: q(".me-star"), root, visual: q(".me-visual"), code: q(".me-code"), preview: q(".me-preview"), cats: q(".me-cats"), chips: q(".me-chips"), tabs: root.querySelectorAll(".me-tab") };
    ed.tabs.forEach((b) => b.addEventListener("click", () => switchMode(b.dataset.mode)));
    q(".me-close").addEventListener("click", closeEditor);
    ed.star.addEventListener("mousedown", (e) => e.preventDefault());
    ed.star.addEventListener("click", keepCurrent);
    q(".me-kb").addEventListener("click", () => { if (cur?.mf && window.mathVirtualKeyboard) { cur.mf.focus(); window.mathVirtualKeyboard.show(); } });
    ed.code.addEventListener("input", () => { if (cur) change(ed.code.value); });
    ed.code.addEventListener("keydown", (e) => { const ch = azertyChar(e); if (ch) { e.preventDefault(); const t = ed.code; t.setRangeText(ch, t.selectionStart, t.selectionEnd, "end"); t.dispatchEvent(new Event("input")); } });
    root.addEventListener("keydown", (e) => {
      const k = e.key.toLowerCase();
      if (e.key === "Escape" || (e.key === "Enter" && (e.ctrlKey || e.metaKey))) { e.preventDefault(); e.stopPropagation(); closeEditor(); }
      else if ((e.ctrlKey || e.metaKey) && k === "e") { e.preventDefault(); e.stopPropagation(); switchMode(cur?.mode === "visual" ? "code" : "visual"); }
      else if ((e.ctrlKey || e.metaKey) && e.altKey && /^[1-8]$/.test(keyDigit(e))) { e.preventDefault(); e.stopPropagation(); const names = [...Object.keys(PALETTE), "Récentes", "Mes gabarits"]; if (names[+keyDigit(e) - 1]) showCat(names[+keyDigit(e) - 1]); }
      else if (e.altKey && !e.ctrlKey && !e.metaKey && /^[1-9]$/.test(keyDigit(e))) { e.preventDefault(); e.stopPropagation(); ed.chips.querySelector(`.me-chip[data-n="${keyDigit(e)}"]`)?.click(); }
      else if ((e.ctrlKey || e.metaKey) && e.shiftKey && k === "s") { e.preventDefault(); e.stopPropagation(); keepCurrent(); }
      else if (e.key === "Enter" && e.shiftKey && !e.ctrlKey && !e.metaKey) { e.preventDefault(); e.stopPropagation(); closeEditor(true); }
      else e.stopPropagation(); // les raccourcis de l'appli (S, M, P…) ne doivent pas se déclencher pendant la saisie
    });
    Object.keys(PALETTE).forEach((name, i) => {
      const b = document.createElement("button");
      b.type = "button"; b.className = "me-cat"; b.textContent = name; b.title = `${name} (Ctrl+Alt+${i + 1})`;
      b.addEventListener("click", () => showCat(name));
      ed.cats.appendChild(b);
    });
    const rb = document.createElement("button");
    rb.type = "button"; rb.className = "me-cat"; rb.textContent = "Récentes"; rb.title = "Vos dernières formules (Ctrl+Alt+7)";
    rb.addEventListener("click", () => showCat("Récentes")); ed.cats.appendChild(rb);
    const mb = document.createElement("button");
    mb.type = "button"; mb.className = "me-cat"; mb.textContent = "Mes gabarits"; mb.title = "Vos formules gardées avec ☆ (Ctrl+Alt+8)";
    mb.addEventListener("click", () => showCat("Mes gabarits")); ed.cats.appendChild(mb);
    document.addEventListener("mousedown", (e) => { // clic ailleurs dans le document : on termine (la formule reste)
      if (cur && !root.hidden && !root.contains(e.target) && !e.target.closest("#mathBtn") && !e.target.closest("math-field") && !document.querySelector("body > .ML__keyboard, .MLK__backdrop")?.contains(e.target)) closeEditor();
    }, true);
    return ed;
  }

  function showCat(name) {
    ed.cats.querySelectorAll(".me-cat").forEach((b) => b.classList.toggle("on", b.textContent === name));
    ed.chips.textContent = "";
    const short = (l) => (l.length > 18 ? l.slice(0, 17) + "…" : l);
    const items = name === "Récentes" ? recents().map((l) => [short(l), l]) : name === "Mes gabarits" ? mine().map((l) => [short(l), l]) : PALETTE[name];
    if (name === "Mes gabarits" && !items.length) { const p = document.createElement("span"); p.className = "me-none"; p.textContent = "Cliquez sur ☆ pendant que vous écrivez une formule pour la garder ici."; ed.chips.appendChild(p); }
    let n = 0;
    for (const [label, latex] of items) {
      const b = document.createElement("button");
      b.type = "button"; b.className = "me-chip"; chipLabel(b, label, name); b.title = latex.replace(/#\?/g, "▢");
      if (++n <= 9) b.dataset.n = n;
      b.addEventListener("mousedown", (e) => e.preventDefault()); // garde le focus dans le champ
      b.addEventListener("click", () => insertTemplate(latex));
      if (name === "Mes gabarits") b.addEventListener("contextmenu", (e) => { e.preventDefault(); saveMine(mine().filter((x) => x !== latex)); showCat(name); syncStar(); });
      ed.chips.appendChild(b);
    }
    ed.palCat = name;
  }

  function insertTemplate(latex) {
    if (!cur) return;
    if (cur.mode === "visual" && cur.mf) {
      cur.mf.insert(latex, { format: "latex", selectionMode: "placeholder", focus: true });
      change(cur.mf.value);
    } else {
      const t = ed.code, s = t.selectionStart, e = t.selectionEnd;
      const first = latex.indexOf("#?"), plain = latex.replace(/#\?/g, "");
      t.setRangeText(plain, s, e, "end");
      if (first >= 0) { t.selectionStart = t.selectionEnd = s + first; }
      t.focus(); change(t.value);
    }
  }

  async function switchMode(mode) {
    if (!cur) return;
    const latex = currentLatex();
    if (mode === "visual" && /\\ce\s*\{/.test(latex)) { // MathLive ne connaît pas \ce : on reste en code
      notify("La chimie (\\ce) se saisit en mode Code", "info", 2500); mode = "code";
    }
    cur.mode = mode;
    ed.tabs.forEach((b) => b.classList.toggle("on", b.dataset.mode === mode));
    ed.root.dataset.mode = mode;
    if (mode === "visual") {
      try { await loadMathLive(); } catch (e) { notify("Saisie visuelle indisponible : mode Code", "err", 3000); return switchMode("code"); }
      if (!cur.mf) {
        const mf = document.createElement("math-field");
        ed.visual.appendChild(mf); cur.mf = mf;
        await customElements.whenDefined("math-field");
        mf.mathVirtualKeyboardPolicy = "manual";
        mf.smartFence = true; mf.smartMode = false;
        mf.smartSuperscript = false; // x^10 doit donner un exposant à deux chiffres : on sort de l'exposant avec Espace ou la flèche →
        mf.inlineShortcuts = { ...mf.inlineShortcuts, vec: "\\vec{#?}", mat: "\\begin{pmatrix} #? & #? \\\\ #? & #? \\end{pmatrix}", sys: "\\begin{cases} #? \\\\ #? \\end{cases}", deg: "^{\\circ}", dx: "\\,dx", rac: "\\sqrt{#?}", frac: "\\frac{#?}{#?}", lim: "\\lim_{#? \\to #?}", sum: "\\sum_{#?}^{#?}", int: "\\int_{#?}^{#?}", Delta: "\\Delta", ds: "\\displaystyle", ang: "\\widehat{#?}", seg: "\\overline{#?}" };
        mf.addEventListener("input", () => { if (cur) change(mf.value, true); });
        mf.addEventListener("keydown", (e) => { // Espace dans un exposant ou un indice : on en sort ; « = » aussi (jamais dans un exposant)
          if (e.ctrlKey || e.metaKey || e.altKey) return;
          if (e.key !== " " && e.key !== "=") return;
          if (!inScript(mf)) return;
          if (e.key === " ") { e.preventDefault(); e.stopPropagation(); }
          for (let k = 0; k < 40 && inScript(mf); k++) mf.executeCommand("moveToNextChar");
        }, true);
        mf.addEventListener("keydown", (e) => { const ch = azertyChar(e); if (ch) { e.preventDefault(); e.stopPropagation(); typeInto(mf, ch); } }, true);
        mf.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.ctrlKey && !e.metaKey) { e.preventDefault(); e.stopPropagation(); closeEditor(e.shiftKey || (cur && onSheet(cur.tb.page))); } }, true);
      }
      cur.mf.value = latex;
      ed.visual.hidden = false; ed.code.hidden = true;
      setTimeout(() => cur?.mf?.focus(), 0);
    } else {
      ed.code.value = latex; ed.visual.hidden = true; ed.code.hidden = false;
      setTimeout(() => ed.code.focus(), 0);
    }
    preview(latex);
  }
  // MathLive transforme une touche Entrée en saut de ligne : à la fermeture on retire ce bloc multi-ligne vide
  const unwrapLines = (s) => { const r = /^\\displaylines\{(.*?)\\\\ ?\}$/s.exec(s || ""); return r && !r[1].includes("\\\\") ? r[1] : s; };
  const currentLatex = () => (cur.mode === "visual" && cur.mf ? cur.mf.value : ed.code.value);

  // Une modification : on met la formule à jour dans le document (aperçu direct derrière l'éditeur)
  function change(latex, fromVisual) {
    const tb = cur.tb;
    if (latexOf(tb) === latex) return;
    setLatex(tb, latex);
    const box = boxEls.get(tb);
    if (box) { const e = box.querySelector(".ed"); e.innerHTML = parasToHtml(tb.paras); box._base = JSON.stringify(readParas(e)); }
    if (!tb.detached) markDirty();
    syncStar();
    clearTimeout(renderTimer);
    renderTimer = setTimeout(() => { paintBox(tb); }, 120);
    preview(latex);
  }
  function preview(latex) {
    const p = ed.preview;
    if (!latex.trim()) { p.textContent = ""; p.className = "me-preview"; return; }
    render(latex, "#111").then((r) => { if (!cur || currentLatex() !== latex) return; p.className = "me-preview"; p.innerHTML = r.svg; const sv = p.firstChild; sv.removeAttribute("style"); sv.setAttribute("width", r.w * 20 + "px"); sv.setAttribute("height", r.h * 20 + "px"); sv.style.maxWidth = "100%"; sv.style.color = "inherit"; })
      .catch((e) => { if (cur && currentLatex() === latex) { p.className = "me-preview bad"; p.textContent = "Syntaxe incomplète ou invalide"; } });
  }

  async function openEditor(tb, isNew) {
    buildEditor();
    if (cur) closeEditor();
    if (!tb.detached) select(tb);
    cur = { tb, mode: null, mf: null, isNew: !!isNew, before: latexOf(tb) };
    ed.root.hidden = false; document.body.classList.add("math-editing");
    showCat(ed.palCat || "Base"); syncStar();
    const latex = latexOf(tb);
    ed.code.value = latex;
    await switchMode(/\\ce\s*\{/.test(latex) ? "code" : (prefs.mathMode === "code" ? "code" : "visual"));
    const box = boxEls.get(tb);
    if (box) {
      box.classList.add("editing");
      const r = box.getBoundingClientRect(), limit = innerHeight - ed.root.offsetHeight - 30; // l'éditeur ne doit pas cacher la formule
      if (r.bottom > limit) window.scrollBy({ top: r.bottom - limit + 40, behavior: "instant" });
    }
  }

  function closeEditor(next) {
    if (!cur) return;
    const { tb } = cur;
    let fin = currentLatex();
    if (cur.mode === "visual" && cur.mf) { const u = unwrapLines(fin); change(u); fin = u; } // dernière frappe pas encore transmise au document : on la synchronise avant de conclure
    rememberRecent(fin);
    if (cur.mode && prefs.mathMode !== cur.mode) { prefs.mathMode = cur.mode; savePrefs(); applyPrefs(); } // le dernier mode utilisé devient le mode d'ouverture
    clearTimeout(renderTimer);
    if (window.mathVirtualKeyboard) try { window.mathVirtualKeyboard.hide(); } catch (e) {}
    ed.root.hidden = true; document.body.classList.remove("math-editing");
    if (cur.mf) { cur.mf.remove(); cur.mf = null; }
    cur = null;
    if (tb.detached) { tb.onDone(latexOf(tb).trim()); return; }
    const empty = !latexOf(tb).trim();
    if (empty) { textboxes = textboxes.filter((x) => x !== tb); if (selected === tb) selected = null; markDirty(); redraw(); }
    else {
      paintBox(tb); boxEls.get(tb)?.classList.remove("editing"); redraw(); select(tb); alignChained(tb); setTimeout(() => pushDown(tb), 250);
      if (next === true) setTimeout(() => { // Maj+Entrée : nouvelle formule juste en dessous (après que la précédente a pris sa vraie hauteur), même taille et même couleur
        const h = Math.max(tb.y1 - tb.y0, tb.size * 1.6), fp = onSheet(tb.page) ? flowPlace(tb.page, tb.size) : null;
        const nt = { ...tb, paras: [[]], page: fp ? fp.page : tb.page, x0: fp ? fp.x : tb.x0, x1: (fp ? fp.x : tb.x0) + (tb.x1 - tb.x0), y0: fp ? fp.y : tb.y1 + 4, y1: (fp ? fp.y : tb.y1 + 4) + h, z: nextZ(), autow: true, math: true };
        delete nt.svg; chainOf.set(nt, tb); textboxes.push(nt); selected = nt; markDirty(); redraw(); openEditor(nt, true);
      }, 180);
    }
  }

  // ---------- touche M, bouton ----------
  document.addEventListener("keydown", (e) => {
    if (e.defaultPrevented || e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.key.toLowerCase() !== "m") return;
    if (/^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName) || e.target.isContentEditable || e.target.closest?.("math-field, #mathEd")) return;
    if (typeof inDoc === "function" && !inDoc()) return;
    e.preventDefault(); newFormula();
  });
  window.addEventListener("DOMContentLoaded", () => {});
  document.getElementById("mathBtn")?.addEventListener("click", () => newFormula());
  // Pour les documents texte : saisir une formule puis la recevoir en image (PNG net, 4×)
  window.mathEditDetached = (latex, onDone) => { const tb = { detached: true, math: true, paras: [], color: "#000000", size: 16, onDone }; setLatex(tb, latex || ""); openEditor(tb, true); };
  window.mathToPng = async (latex) => {
    const r = await render(latex, "#000000"), svg = sizedSvg(r, 16, "#000000"), w = r.w * 16, h = r.h * 16, k = 4;
    const img = new Image(); img.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(svg);
    await img.decode();
    const c = document.createElement("canvas"); c.width = Math.ceil(w * k); c.height = Math.ceil(h * k);
    c.getContext("2d").drawImage(img, 0, 0, c.width, c.height);
    return { data: c.toDataURL("image/png"), w, h };
  };
  window.mathNew = newFormula;
  window.mathOpen = openEditor;
})();
