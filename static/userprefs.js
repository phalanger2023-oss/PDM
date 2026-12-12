// Réglages liés au compte DeepWell : copiés sur le serveur (par compte), retrouvés sur n'importe quel appareil.
// Le navigateur garde une copie locale (affichage immédiat) ; si le compte a d'autres réglages, ils sont chargés puis la page se recharge une seule fois.
(function () {
  "use strict";
  const KEYS = ["prefs", "pdm.mathRecent", "pdm.mathMine"];
  let active = false, muted = false, timer = 0, dirty = false;
  let hadLocal = false; try { hadLocal = localStorage.getItem("prefs") !== null; } catch (e) {} // appareil vierge : le compte l'emporte, même si l'appli écrit ses valeurs par défaut au démarrage
  const snapshot = () => { const o = {}; try { for (const k of KEYS) { const v = localStorage.getItem(k); if (v !== null) o[k] = v; } } catch (e) {} return o; };
  const push = () => { timer = 0; dirty = false; if (!active) return; fetch("/api/userprefs", { method: "PUT", keepalive: true, headers: { "Content-Type": "application/json" }, body: JSON.stringify({ data: snapshot() }) }).catch(() => {}); };
  const schedule = () => { if (muted) return; dirty = true; if (!active) return; clearTimeout(timer); timer = setTimeout(push, 800); };
  const P = Storage.prototype, set = P.setItem, del = P.removeItem;
  P.setItem = function (k, v) { set.call(this, k, v); if (this === localStorage && KEYS.includes(k)) schedule(); };
  P.removeItem = function (k) { del.call(this, k); if (this === localStorage && KEYS.includes(k)) schedule(); };

  // un rechargement juste après un changement ne doit rien perdre
  addEventListener("pagehide", () => { if (dirty && active) push(); });
  document.addEventListener("visibilitychange", () => { if (document.visibilityState === "hidden" && dirty && active) push(); });

  fetch("/api/userprefs", { credentials: "same-origin" }).then((r) => (r.ok ? r.json() : null)).then((r) => {
    if (!r) return;
    active = true;
    if (!r.data || (dirty && hadLocal)) { push(); return; } // premier passage, ou réglage modifié avant la réponse du serveur : la version locale gagne // premier passage avec ce compte : les réglages de cet appareil deviennent ceux du compte
    muted = true; let changed = false;
    try {
      const local = snapshot();
      for (const k of KEYS) {
        if (k in r.data && local[k] !== r.data[k]) { set.call(localStorage, k, r.data[k]); changed = true; }
        else if (!(k in r.data) && k in local) { del.call(localStorage, k); changed = true; }
      }
    } catch (e) {}
    muted = false;
    if (changed && !sessionStorage.getItem("pdm.prefsReloaded")) { try { sessionStorage.setItem("pdm.prefsReloaded", "1"); } catch (e) {} location.reload(); }
  }).catch(() => {});
})();
