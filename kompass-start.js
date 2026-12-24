/* Kompass-Start: „‹ Zurück“ zur Kompass-Startseite – nur sichtbar, wenn die App von dort geöffnet wurde.
   Geteilte Links bleiben eigenständig und zeigen nichts. Optional: data-ziel="CSS-Auswahl", data-frei="1" am Script-Tag. */
(function () {
  "use strict";
  var ich = document.currentScript, URL_ = "https://start.kompassapps.de", von = false;
  try {
    if (/^https:\/\/start\.kompassapps\.de/.test(document.referrer)) sessionStorage.setItem("kompassVonStart", "1");
    von = sessionStorage.getItem("kompassVonStart") === "1";
  } catch (e) {}
  if (!von) return;
  function sichtbar(e) { var r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0; }
  function zeile(h) {
    /* erste waagrechte Flex-Zeile im Kopf suchen */
    var L = [h].concat([].slice.call(h.querySelectorAll("*"))), W = h.getBoundingClientRect().width;
    for (var i = 0; i < L.length && i < 40; i++) {
      var c = getComputedStyle(L[i]);
      if (/flex/.test(c.display) && !/column/.test(c.flexDirection) && L[i].getBoundingClientRect().width > W * 0.6) return L[i];
    }
    return null;
  }
  function bauen() {
    if (document.querySelector(".kz-zurueck")) return;
    var a = document.createElement("a");
    a.className = "kz-zurueck"; a.href = URL_; a.setAttribute("aria-label", "Zurück zur Startseite");
    a.innerHTML = '‹<span class="kzt"> Zurück</span>';
    var s = document.createElement("style");
    s.textContent = ".kz-zurueck{display:inline-flex!important;align-items:center;justify-content:center;gap:4px;flex:0 0 auto!important;width:auto;font:700 13px/1 'JetBrains Mono',ui-monospace,Consolas,monospace!important;color:inherit;text-decoration:none!important;border:1px solid color-mix(in srgb,currentColor 25%,transparent);border-radius:10px;min-height:34px;padding:0 12px;margin:0 8px 0 0;background:color-mix(in srgb,currentColor 6%,transparent);white-space:nowrap;box-sizing:border-box}" +
      ".kz-zurueck:active{transform:scale(.96)}" +
      "@media(max-width:520px){.kz-zurueck:not(.voll) .kzt{display:none}.kz-zurueck:not(.voll){padding:0 11px;font-size:17px!important}}" +
      ".kz-zurueck.voll{margin:0 0 10px}" +
      ".kz-zurueck.frei{position:fixed;left:50%;transform:translateX(-50%);top:calc(6px + env(safe-area-inset-top));z-index:99999;color:#fff;background:rgba(0,0,0,.6);border-color:rgba(255,255,255,.3);margin:0;min-height:28px;font-size:12px!important;padding:0 10px}";
    document.head.appendChild(s);
    var z = ich && ich.getAttribute("data-ziel"), host = z && document.querySelector(z);
    if (host) { host.insertBefore(a, host.firstChild); if (!/flex/.test(getComputedStyle(host).display)) a.classList.add("voll"); return; }
    var h = !(ich && ich.getAttribute("data-frei")) && document.querySelector("header");
    if (h && sichtbar(h)) {
      var f = zeile(h);
      if (f) f.insertBefore(a, f.firstChild); else { a.classList.add("voll"); h.insertBefore(a, h.firstChild); }
    } else { a.classList.add("frei"); a.innerHTML = "‹ Zurück"; document.body.appendChild(a); }
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", bauen); else bauen();
})();
