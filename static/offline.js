// Mode hors ligne : le script « sw.js » garde l'application et les documents ouverts sur l'appareil ; ici, l'avertissement et le renvoi au retour du réseau.
(() => {
  if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => {});
  let off = false;
  const say = (t, k, ms) => { try { if (typeof notify === "function") notify(t, k, ms); } catch (e) {} };
  const refresh = () => { try { if (typeof renderSaveState === "function") renderSaveState(); } catch (e) {} };
  window.addEventListener("offline", () => { off = true; refresh(); say("Hors ligne : vous pouvez continuer, tout est gardé sur cet appareil.", "ok", 4000); });
  window.addEventListener("online", () => {
    refresh();
    if (off) say("Réseau retrouvé.", "ok", 2500);
    off = false;
    try { if (typeof saveState !== "undefined" && saveState === "error" && typeof flushSave === "function") flushSave(); } catch (e) {}
  });
})();
