// Listes et mise en page au clavier dans les zones de texte du PDF (comme dans DeepWell) :
//  · « - » ou « * » puis espace  → puce « • » ; « 1. » puis espace → liste numérotée ;
//  · Entrée dans une liste → l'élément suivant (le numéro suit) ; Entrée sur un élément vide → on sort de la liste ; Retour arrière juste après la puce → la retire ;
//  · Tab / Maj+Tab → niveau plus loin / moins loin (4 espaces ; la puce change de forme) ;
//  · Ctrl+Maj+8 / Ctrl+Maj+7 → puces / numérotation sur les paragraphes sélectionnés (re-appui : on enlève) ;
//  · Ctrl+Maj+L / E / R → texte à gauche / centré / à droite.
// Une liste est du vrai texte (« • mot ») : elle s'écrit telle quelle dans le PDF, sans rien de spécial à réenregistrer.
(() => {
  const BUL = ["•", "–"];                       // une puce par niveau (jeux de caractères sûrs pour le PDF)
  const PRE = /^( *)(?:([•–])|(\d{1,3})[.)]) /;  // espaces de niveau, puis puce ou « n. »
  const bulFor = (indent) => BUL[Math.floor(indent / 4) % BUL.length];

  // texte de la zone, avec « \n » pour chaque saut de ligne ; positions comptées dans ce texte
  function walk(ed, fn) { // fn(node, text|null) pour chaque texte ou <br>, dans l'ordre
    const w = document.createTreeWalker(ed, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT);
    for (let n = w.nextNode(); n; n = w.nextNode()) {
      if (n.nodeType === 3) fn(n, n.nodeValue.replace(/ /g, " "));
      else if (n.tagName === "BR") fn(n, "\n");
    }
  }
  const fullText = (ed) => { let t = ""; walk(ed, (n, s) => { t += s; }); return t; };
  function caretOffset(ed, node, off) { // position (dans fullText) d'un point de la sélection
    let pos = 0, found = -1;
    walk(ed, (n, s) => {
      if (found >= 0) return;
      if (n === node) { found = pos + (n.nodeType === 3 ? Math.min(off, s.length) : 0); return; }
      pos += s.length;
    });
    if (found >= 0) return found;
    if (node === ed || ed.contains(node)) { // point dans un élément (ex. après un <br>) : on compte jusqu'à l'enfant visé
      let p = 0, hit = false; const stop = node === ed ? ed.childNodes[off] || null : node.childNodes[off] || null;
      const w = document.createTreeWalker(ed, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT);
      for (let n = w.nextNode(); n && !hit; n = w.nextNode()) {
        if (n === stop) { hit = true; break; }
        if (n.nodeType === 3) p += n.nodeValue.length; else if (n.tagName === "BR") p += 1;
      }
      return hit ? p : fullText(ed).length;
    }
    return 0;
  }
  function pointAt(ed, off) { // inverse : [nœud, décalage] pour une position du texte
    let pos = 0, res = null;
    walk(ed, (n, s) => {
      if (res) return;
      if (n.nodeType === 3 && off <= pos + s.length) res = [n, off - pos];
      else if (n.nodeType === 1 && off === pos) res = [n.parentNode, [...n.parentNode.childNodes].indexOf(n)]; // juste avant un <br>
      pos += s.length;
    });
    return res || [ed, ed.childNodes.length];
  }
  function select(ed, a, b = a) {
    const [n1, o1] = pointAt(ed, a), [n2, o2] = b === a ? [n1, o1] : pointAt(ed, b);
    const r = document.createRange(); r.setStart(n1, o1); r.setEnd(n2, o2);
    const s = getSelection(); s.removeAllRanges(); s.addRange(r);
  }
  const replace = (ed, a, b, text) => { select(ed, a, b); document.execCommand(text ? "insertText" : "delete", false, text || undefined); };

  function selection(ed) {
    const s = getSelection(); if (!s.rangeCount || !ed.contains(s.anchorNode)) return null;
    const T = fullText(ed), a = caretOffset(ed, s.anchorNode, s.anchorOffset), f = caretOffset(ed, s.focusNode, s.focusOffset);
    return { T, from: Math.min(a, f), to: Math.max(a, f), collapsed: s.isCollapsed };
  }
  const lineStart = (T, i) => T.lastIndexOf("\n", i - 1) + 1;
  const lineEnd = (T, i) => { const e = T.indexOf("\n", i); return e < 0 ? T.length : e; };

  // ---- titres : « # », « ## », « ### » + espace (comme dans DeepWell) ; Ctrl+Maj+1/2/3 titre, Ctrl+Maj+0 texte normal
  const paraIndex = (T, i) => (T.slice(0, i).match(/\n/g) || []).length;
  function setHeading(ed, level, from, to, caret) { // level 0 = texte normal ; s'applique aux paragraphes entre from et to
    const T = fullText(ed), a = paraIndex(T, from), b = paraIndex(T, to);
    const paras = readParas(ed);
    for (let i = a; i <= b && i < paras.length; i++) {
      if (level && !paras[i].length) { paras[i] = [{ t: "", h: level, b: 1 }]; if (i === a) caret += 1; } // ligne vide : repère invisible
      for (const r of paras[i]) { if (level) { r.h = level; r.b = 1; } else { if (r.h) delete r.b; delete r.h; } }
    }
    ed.innerHTML = parasToHtml(paras);
    select(ed, caret);
    ed.dispatchEvent(new Event("input", { bubbles: true }));
  }
  const levelAt = (ed, pos) => { const p = readParas(ed)[paraIndex(fullText(ed), pos)] || []; return Math.max(0, ...p.map((r) => r.h || 0)); };

  function spaceCase(e, ed, S, ls) { // « - », « * » ou « # » au début d'un paragraphe, puis espace
    const before = S.T.slice(ls, S.from), sp = /^( *)([-*])$/.exec(before);
    if (/^#{1,3}$/.test(before)) { e.preventDefault(); replace(ed, ls, S.from, ""); setHeading(ed, before.length, ls, ls, ls); return true; }
    if (sp) { e.preventDefault(); replace(ed, ls, S.from, sp[1] + bulFor(sp[1].length) + " "); return true; }
    return false; // « 1. » reste tel quel : c'est déjà le texte de la liste, Entrée donnera « 2. »
  }
  /** Claviers virtuels (tablette, Chromebook tactile) : la touche Espace n'y envoie pas « " " » à keydown ; « beforeinput » marche partout. */
  function before(e, ed) {
    if (e.inputType !== "insertText" || e.data !== " " || e.isComposing) return false;
    const S = selection(ed); if (!S || !S.collapsed) return false;
    return spaceCase(e, ed, S, lineStart(S.T, S.from));
  }

  /** Retourne true si la touche a été prise en charge. ctx.markDirty est appelé par l'événement « input » déclenché par execCommand. */
  function key(e, ed, tb, api) {
    if (e.isComposing) return false;
    const ctrl = e.ctrlKey || e.metaKey;
    // ---- mise en page : Ctrl+Maj+L / E / R
    if (ctrl && e.shiftKey && !e.altKey && ["l", "e", "r"].includes(e.key.toLowerCase())) {
      e.preventDefault(); e.stopPropagation(); api.align({ l: 0, e: 1, r: 2 }[e.key.toLowerCase()]); return true;
    }
    // ---- listes sur la sélection : Ctrl+Maj+8 (puces) / Ctrl+Maj+7 (numérotées)
    if (ctrl && e.shiftKey && !e.altKey) {
      const d = window.PDMKeys ? PDMKeys.digit(e) : e.key;
      if (["0", "1", "2", "3"].includes(d)) {
        const S0 = selection(ed); if (!S0) return false;
        e.preventDefault(); e.stopPropagation(); setHeading(ed, Number(d), S0.from, S0.to, S0.to); return true;
      }
      if (d === "8" || d === "7") { e.preventDefault(); e.stopPropagation(); toggleList(ed, d === "7" ? "ol" : "ul"); return true; }
      return false;
    }
    if (ctrl || e.altKey) return false;
    const S = selection(ed); if (!S) return false;
    const ls = lineStart(S.T, S.from), le = lineEnd(S.T, S.from), line = S.T.slice(ls, le), m = PRE.exec(line);
    // ---- espace après « - », « * » ou « 1. » au début d'un paragraphe
    if (e.key === " " && S.collapsed) return spaceCase(e, ed, S, ls);
    if (!m) {
      const lv = (e.key === "Enter" || e.key === "Backspace") && S.collapsed ? levelAt(ed, S.from) : 0;
      if (lv && e.key === "Backspace" && S.from <= ls + (S.T[ls] === "\u200b" ? 1 : 0)) { e.preventDefault(); setHeading(ed, 0, ls, ls, ls); return true; } // début d'un titre : il redevient du texte normal
      if (lv && e.key === "Enter" && !e.shiftKey && S.from === le) { // fin d'un titre : la ligne suivante est du texte normal
        e.preventDefault();
        const paras = readParas(ed); paras.splice(paraIndex(S.T, S.from) + 1, 0, []);   // nouvelle ligne vide, en texte normal
        ed.innerHTML = parasToHtml(paras); select(ed, S.from + 1);
        ed.dispatchEvent(new Event("input", { bubbles: true }));
        return true;
      }
      return false;
    }
    const plen = m[0].length, indent = m[1].length;
    if (e.key === "Enter" && !e.shiftKey && S.collapsed && S.from >= ls + plen) {
      e.preventDefault();
      if (api.freezeWidth) api.freezeWidth();
      if (le === ls + plen) { replace(ed, ls, le, ""); return true; } // élément vide : on sort de la liste
      const next = m[3] ? `${m[1]}${Number(m[3]) + 1}${line[m[0].indexOf(m[3]) + m[3].length]} ` : `${m[1]}${m[2]} `;
      document.execCommand("insertLineBreak"); document.execCommand("insertText", false, next); return true;
    }
    if (e.key === "Backspace" && S.collapsed && S.from === ls + plen) { e.preventDefault(); replace(ed, ls, ls + plen, ""); return true; }
    if (e.key === "Tab") {
      e.preventDefault();
      const ni = e.shiftKey ? Math.max(0, indent - 4) : Math.min(16, indent + 4);
      if (ni === indent) return true;
      const mark = m[3] ? m[0].slice(indent) : `${bulFor(ni)} `;
      replace(ed, ls, ls + plen, " ".repeat(ni) + mark); return true;
    }
    return false;
  }

  function toggleList(ed, kind) { // sur tous les paragraphes touchés par la sélection ; re-appui = on enlève
    const S = selection(ed); if (!S) return;
    const a = lineStart(S.T, S.from), b = lineEnd(S.T, S.collapsed ? S.from : Math.max(S.from, S.to - 1));
    const starts = []; for (let p = a; p <= b; ) { starts.push(p); const e = S.T.indexOf("\n", p); if (e < 0 || e >= b) break; p = e + 1; }
    const lines = starts.map((p) => { const t = S.T.slice(p, lineEnd(S.T, p)); const m = PRE.exec(t); return { p, t, m }; });
    const has = (l) => !!l.m && (kind === "ol" ? !!l.m[3] : !!l.m[2]);
    const off = lines.every((l) => has(l) || !l.t.trim());              // tous déjà dans ce type de liste : on enlève
    let n = 0; const edits = [];
    for (const l of lines) {
      if (off) { if (l.m) edits.push([l.p, l.p + l.m[0].length, ""]); continue; }
      if (!l.t.trim()) continue;
      const ind = l.m ? l.m[1] : "", mark = kind === "ol" ? `${++n}. ` : `${bulFor(ind.length)} `;
      edits.push([l.p, l.p + (l.m ? l.m[0].length : 0), ind + mark]);
    }
    let delta = 0; edits.forEach(([x, y, t]) => { delta += t.length - (y - x); });
    for (const [x, y, t] of edits.reverse()) replace(ed, x, y, t);   // de la fin au début : les positions restent valables
    if (edits.length) select(ed, a, b + delta);                       // la sélection reste sur les mêmes paragraphes (on peut enchaîner Ctrl+Maj+8 puis 7)
  }

  // Zone de texte seulement sélectionnée (pas en cours d'édition) : Ctrl+Maj+L / E / R aligne quand même
  document.addEventListener("keydown", (e) => {
    if (!(e.ctrlKey || e.metaKey) || !e.shiftKey || e.altKey || !["l", "e", "r"].includes(e.key.toLowerCase())) return;
    const a = document.activeElement; if (a && (a.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName))) return;
    if (typeof selected === "undefined" || !selected || !selected.paras || typeof applyStyle !== "function") return;
    e.preventDefault(); applyStyle({ align: { l: 0, e: 1, r: 2 }[e.key.toLowerCase()] });
  });

  window.TBLists = { key, before, toggleList, PRE };
})();
