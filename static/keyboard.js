// Disposition du clavier : détectée automatiquement (API du navigateur, sinon apprise au fil des touches tapées), réglable dans Réglages.
// Gère le clavier français (AZERTY), belge (AZERTY) et les autres (QWERTY…) : touches des chiffres, raccourcis qui en dépendent.
(function () {
  "use strict";
  // caractères de la rangée des chiffres SANS Maj (les chiffres s'obtiennent avec Maj)
  const ROWS = {
    fr: { Digit1: "&", Digit2: "é", Digit3: '"', Digit4: "'", Digit5: "(", Digit6: "-", Digit7: "è", Digit8: "_", Digit9: "ç", Digit0: "à" },
    be: { Digit1: "&", Digit2: "é", Digit3: '"', Digit4: "'", Digit5: "(", Digit6: "§", Digit7: "è", Digit8: "!", Digit9: "ç", Digit0: "à" },
  };
  const NAMES = { fr: "Français (AZERTY)", be: "Belge (AZERTY)", qwerty: "QWERTY / autre" };
  const KEY = "pdm.kbDetected";
  let detected = null; try { detected = localStorage.getItem(KEY); } catch (e) {}
  if (!NAMES[detected]) detected = null;
  const listeners = [];
  const setDetected = (d) => { if (!d || d === detected) return; detected = d; try { localStorage.setItem(KEY, d); } catch (e) {} listeners.forEach((f) => { try { f(); } catch (e) {} }); };

  /** Disposition d'après la table touche physique → caractère fournie par le navigateur (Chrome, Brave, Edge). */
  function fromMap(map) {
    const g = (c) => map.get(c);
    if (g("KeyQ") === "a" || g("KeyA") === "q") return g("Digit6") === "§" || g("Digit8") === "!" ? "be" : "fr";
    return "qwerty";
  }
  if (navigator.keyboard && navigator.keyboard.getLayoutMap) navigator.keyboard.getLayoutMap().then((m) => setDetected(fromMap(m))).catch(() => {});

  // Repli, et suivi en direct (clavier externe branché…) : chaque touche tapée sans Maj/Ctrl/Alt donne un indice.
  window.addEventListener("keydown", (e) => {
    if (e.ctrlKey || e.altKey || e.metaKey || e.isComposing || !e.key || e.key.length !== 1) return;
    const lo = e.key.toLowerCase();
    if (e.code === "KeyQ") setDetected(lo === "a" ? (detected === "be" ? "be" : "fr") : lo === "q" ? "qwerty" : null);
    else if (e.code === "KeyA" && lo === "q" && !detected) setDetected("fr");
    else if (!e.shiftKey && (e.code === "Digit6" || e.code === "Digit8") && detected !== "qwerty") {
      if (e.code === "Digit6") setDetected(e.key === "§" ? "be" : e.key === "-" ? "fr" : null);
      else setDetected(e.key === "!" ? "be" : e.key === "_" ? "fr" : null);
    }
  }, true);

  const pref = () => { try { return typeof prefs !== "undefined" && prefs && prefs.kbLayout ? prefs.kbLayout : "auto"; } catch (e) { return "auto"; } };
  const layout = () => { const p = pref(); return NAMES[p] ? p : detected || (/^fr/i.test(navigator.language || "") ? "fr" : "qwerty"); };

  window.PDMKeys = {
    NAMES,
    layout,
    detected: () => detected,
    label: () => NAMES[layout()],
    isAzerty: () => layout() !== "qwerty",
    /** Caractères de la rangée des chiffres sans Maj (null si le clavier donne directement les chiffres). */
    digitRow: () => ROWS[layout()] || null,
    /** Chiffre de la touche tapée, quelle que soit la disposition (rangée du haut ou pavé numérique). */
    digit(e) { const c = /^(?:Digit|Numpad)([0-9])$/.exec(e.code || ""); return c ? c[1] : /^[0-9]$/.test(e.key || "") ? e.key : ""; },
    /** Touche « ? » : sur AZERTY la touche « ? , » ; sur QWERTY Maj + « / » (ou le caractère « ? » tel quel). */
    isHelpKey(e) {
      if (e.ctrlKey || e.metaKey || e.altKey) return false;
      if (e.key === "?") return true;
      return this.isAzerty() ? e.code === "Comma" : e.code === "Slash" && e.shiftKey;
    },
    onChange: (f) => listeners.push(f),
  };
})();
