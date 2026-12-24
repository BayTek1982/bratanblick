/* Kompass Farben – Standard-Farbschemata für alle Kompass-Apps
   Auto · Hell · Dunkel · Mitternacht · Grau · Schwarz · Sepia + Helligkeit
   Funktioniert zusätzlich zum eigenen Hell/Dunkel-Schalter der App.
   Gespeichert nur auf diesem Gerät (localStorage "kompassFarben"). */
(function () {
  "use strict";
  var ICH = document.currentScript;
  var KEY = "kompassFarben";
  var root = document.documentElement;
  var VOR = {
    mitternacht: { d: 1, bg: "#0a1230", s1: "#111b40", s2: "#16224e", line: "#22305e", ink: "#e3e9ff", mut: "#8f9cc8" },
    grau:        { d: 1, bg: "#1c1d20", s1: "#26282c", s2: "#2e3035", line: "#36383d", ink: "#e9e9ea", mut: "#9a9ca3" },
    schwarz:     { d: 1, bg: "#000000", s1: "#0f0f12", s2: "#18181c", line: "#222228", ink: "#f2f2f2", mut: "#8c8c94" },
    sepia:       { d: 0, bg: "#f5eedf", s1: "#fbf6ea", s2: "#efe6d2", line: "#ddd2bb", ink: "#2b2418", mut: "#6f6450" }
  };
  var DUNKEL = { d: 1, bg: "#05080d", s1: "#0f1620", s2: "#0b1118", line: "#1b2532", ink: "#dfe6ef", mut: "#8b97a8" };
  var HELL = { d: 0, bg: "#f3f5f9", s1: "#ffffff", s2: "#eef2f7", line: "#dde3ec", ink: "#14181f", mut: "#5b6575" };
  var THEMEN = [["auto", "◐ Auto"], ["hell", "☀ Hell"], ["dunkel", "☾ Dunkel"], ["mitternacht", "🌌 Mitternacht"], ["grau", "🌫️ Grau"], ["schwarz", "⚫ Schwarz"], ["sepia", "📜 Sepia"]];
  /* Variablennamen der verschiedenen Apps je Rolle */
  var ROLLEN = {
    bg:   ["--bg", "--hdr", "--head", "--hg", "--grund"],
    s1:   ["--panel", "--sf", "--s1", "--surf", "--card", "--surface", "--flaeche", "--karte", "--tile", "--pn", "--hd"],
    s2:   ["--panel2", "--sf2", "--s2", "--card2", "--surface2", "--chipbg", "--chip", "--bg2", "--flaeche2", "--karte2", "--tile2", "--taste", "--inset", "--p2"],
    line: ["--line", "--ln", "--linie", "--line2", "--line3", "--rand", "--kante", "--line-strong"],
    ink:  ["--ink", "--text", "--tx", "--fg", "--txt", "--ink-soft", "--text2", "--txt2"],
    mut:  ["--mut", "--mute", "--muted", "--mu", "--ink2", "--grau", "--ink-muted", "--leise", "--soft", "--soft2", "--dim"]
  };
  var st = { t: "app", br: 0 };
  try { var g = JSON.parse(localStorage.getItem(KEY) || "null"); if (g && typeof g === "object") st = Object.assign(st, g); } catch (e) {}

  function hx(h) {
    h = (h || "").trim();
    var m = /^#([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(h);
    if (m) { var s = m[1]; if (s.length === 3) s = s.replace(/./g, "$&$&"); var n = parseInt(s, 16); return [n >> 16 & 255, n >> 8 & 255, n & 255]; }
    m = /rgba?\(\s*([\d.]+)[ ,]+([\d.]+)[ ,]+([\d.]+)/i.exec(h);
    return m ? [+m[1], +m[2], +m[3]] : null;
  }
  function toHx(a) { return "#" + a.map(function (v) { return Math.max(0, Math.min(255, Math.round(v))).toString(16).padStart(2, "0"); }).join(""); }
  function shade(h, f) { var c = hx(h); if (!c) return null; if (!f) return toHx(c); return toHx(c.map(function (v) { return f > 0 ? v + (255 - v) * f : v * (1 + f); })); }

  var gesetzt = [], amBodyInit;
  function aufraeumen() { gesetzt.forEach(function (k) { root.style.removeProperty(k); if (amBody && document.body) document.body.style.removeProperty(k); }); gesetzt = []; root.style.removeProperty("color-scheme"); }
  function setze(k, v) { root.style.setProperty(k, v); if (amBody && document.body) document.body.style.setProperty(k, v); gesetzt.push(k); }
  function vorhanden(cs, name) { return cs.getPropertyValue(name).trim() !== ""; }
  function farbeLesen(name) {
    /* light-dark() & Co. in eine echte Farbe umrechnen */
    var p = document.createElement("i"); p.style.cssText = "position:absolute;width:0;height:0;visibility:hidden;color:var(" + name + ")";
    (document.body || root).appendChild(p); var c = getComputedStyle(p).color; p.remove(); return c;
  }

  var lookApp = root.hasAttribute("data-look") || /data-look/.test(document.head ? document.head.innerHTML : "");
  var basisModus = null; /* "dark" | "light", wenn ein Vor-Schema aktiv ist */
  var cssText = "";
  try { document.querySelectorAll("style").forEach(function (e) { if (e.id !== "kfCss") cssText += e.textContent; }); } catch (e) {}
  var hatThema = cssText.indexOf("data-thema") >= 0;
  var amBody = /body\.(hell|light)/.test(cssText); /* App legt ihre Farben am body fest */
  function klassen(hell) {
    var b = document.body;
    if (/html\.light|:root\.light/.test(cssText)) root.classList.toggle("light", hell);
    if (!b) return;
    if (/body\.hell/.test(cssText)) b.classList.toggle("hell", hell);
    if (/body\.light/.test(cssText)) b.classList.toggle("light", hell);
  }
  function modusSetzen(m) {
    basisModus = m;
    if (lookApp) { if (m === "dark") root.setAttribute("data-look", "dark"); else root.removeAttribute("data-look"); }
    if (root.getAttribute("data-theme") !== m) root.setAttribute("data-theme", m);
    if (hatThema) { var t = m === "light" ? "hell" : "dunkel"; if (root.getAttribute("data-thema") !== t) root.setAttribute("data-thema", t); }
    klassen(m === "light");
  }

  function anwenden() {
    aufraeumen();
    var p = VOR[st.t], f = (+st.br || 0) / 100;
    if (st.t === "hell" || st.t === "dunkel") {
      modusSetzen(st.t === "hell" ? "light" : "dark");
    } else if (st.t === "auto") {
      modusSetzen(matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
    } else if (p) {
      modusSetzen(p.d ? "dark" : "light");
    } else { basisModus = null; }
    var cs = getComputedStyle(amBody && document.body ? document.body : root);
    /* App ohne eigenes helles Design: Hell selbst nachbauen */
    if (!p && basisModus) {
      var b0 = hx(farbeLesen("--bg")), hgB = hx(getComputedStyle(document.body || root).backgroundColor);
      if (!vorhanden(cs, "--bg")) b0 = hgB || b0;
      var hellJetzt = b0 && (0.299 * b0[0] + 0.587 * b0[1] + 0.114 * b0[2]) > 140;
      if (b0 && basisModus === "light" && !hellJetzt) p = HELL;
      if (b0 && basisModus === "dark" && hellJetzt) p = DUNKEL;
      root.style.setProperty("color-scheme", basisModus);
    }
    Object.keys(ROLLEN).forEach(function (rolle) {
      ROLLEN[rolle].forEach(function (name) {
        if (!vorhanden(cs, name)) return;
        var v = p ? p[rolle] : null;
        if (rolle === "ink" || rolle === "mut") { if (v) setze(name, v); return; }
        if (!v && !f) return;
        if (!v) v = farbeLesen(name);
        var n = shade(v, f); if (n) setze(name, n);
      });
    });
    if (p) root.style.setProperty("color-scheme", p.d ? "dark" : "light");
    root.classList.toggle("kf-hell", !!(p && !p.d)); /* für App-eigene feste Farben */
    var m = document.querySelector('meta[name="theme-color"]');
    if (m && p) m.setAttribute("content", p.bg);
    zeigen();
  }

  /* Eigene Hell/Dunkel/Auto-Knöpfe der App finden */
  var EIGEN = ".theme, #theme, .thema, #thema, #themeBtn, #themaBtn, #btnTheme, #btnThema, #tbtn, .themaknopf" + (ICH && ICH.getAttribute("data-eigen") ? ", " + ICH.getAttribute("data-eigen") : "");
  function appKnopf(art) {
    var w = { hell: /hell|light/i, dunkel: /dunkel|dark/i, auto: /auto/i }[art];
    var kn = document.querySelectorAll(".theme button, #theme button, .thema button, #thema button, [data-theme-set], [role=group][aria-label*=arb] button, [role=group][aria-label*=arstell] button, [role=group][aria-label*=esign] button, [role=group][aria-label*=chema] button");
    for (var i = 0; i < kn.length; i++) {
      var b = kn[i]; if (b.closest("#kfMenue") || b.id === "kfKnopf") continue;
      var t = (b.textContent || "") + " " + (b.getAttribute("aria-label") || "") + " " + (b.title || "") + " " + Object.values(b.dataset).join(" ");
      if (w.test(t) && !(art === "dunkel" && /hell|light/i.test(t) && !/dunkel|dark/i.test(t))) return b;
    }
    return null;
  }

  function waehlen(t) {
    st.t = t; speichern();
    if (t === "hell" || t === "dunkel" || t === "auto") {
      var b = appKnopf(t);
      aufraeumen(); basisModus = null;
      if (b) { st.t = "app"; b.dataset.kfIntern = "1"; b.click(); delete b.dataset.kfIntern; }
      /* ohne eigenen Schalter der App: Kompass Farben merkt sich Hell/Dunkel/Auto selbst */
      st.zuletzt = t; speichern();
    }
    anwenden();
    try { window.dispatchEvent(new Event("resize")); } catch (e) {} /* Diagramme neu zeichnen lassen */
  }
  function speichern() { try { localStorage.setItem(KEY, JSON.stringify(st)); } catch (e) {} }

  /* Wenn die App ihr Schema selbst umstellt, Vor-Schema wieder durchsetzen */
  new MutationObserver(function () {
    if (!basisModus) return;
    if (root.getAttribute("data-theme") !== basisModus) root.setAttribute("data-theme", basisModus);
    if (hatThema && root.getAttribute("data-thema") !== (basisModus === "light" ? "hell" : "dunkel")) root.setAttribute("data-thema", basisModus === "light" ? "hell" : "dunkel");
    if (lookApp) { var l = root.getAttribute("data-look"); if (basisModus === "dark" && l !== "dark") root.setAttribute("data-look", "dark"); if (basisModus === "light" && l) root.removeAttribute("data-look"); }
  }).observe(root, { attributes: true, attributeFilter: ["data-theme", "data-look", "data-thema"] });

  /* Klick auf den eigenen Schalter der App beendet ein Vor-Schema */
  document.addEventListener("click", function (e) {
    var b = e.target.closest && e.target.closest("button");
    if (!b || b.dataset.kfIntern || b.closest("#kfMenue") || b.id === "kfKnopf") return;
    if (b.closest(EIGEN) || /^(☾|☀|◐|🌙|☀️)/.test((b.textContent || "").trim())) {
      if (VOR[st.t]) { st.t = "app"; speichern(); basisModus = null; setTimeout(anwenden, 30); }
      else setTimeout(anwenden, 30);
    }
  }, true);

  /* ---------- Oberfläche ---------- */
  var CSS = "#kfKnopf{display:inline-flex;align-items:center;justify-content:center;min-width:36px;min-height:34px;border:1px solid color-mix(in srgb,currentColor 25%,transparent);background:color-mix(in srgb,currentColor 6%,transparent);color:inherit;border-radius:10px;font-size:16px;cursor:pointer;padding:4px 8px;margin-left:6px;flex:0 0 auto}" +
    "@media(max-width:480px){.kf-eigen:not([hidden]){display:none!important}}" +
    "#kfKnopf.ecke{position:absolute;right:10px;top:10px;z-index:6}" +
    "#kfKnopf.an{border-color:#f5c542;box-shadow:0 0 0 1px #f5c542 inset}" +
    "#kfKnopf.frei{position:fixed;right:10px;top:calc(10px + env(safe-area-inset-top));z-index:9999;background:color-mix(in srgb,Canvas 85%,transparent);color:CanvasText}" +
    "#kfMenue{position:fixed;right:10px;top:calc(60px + env(safe-area-inset-top));z-index:10000;width:min(330px,calc(100vw - 20px));max-height:calc(100vh - 80px);overflow:auto;background:Canvas;color:CanvasText;border:1px solid color-mix(in srgb,CanvasText 18%,transparent);border-radius:16px;padding:12px 14px 14px;box-shadow:0 14px 40px rgba(0,0,0,.45);font:14px/1.4 Inter,system-ui,sans-serif}" +
    "#kfMenue[hidden]{display:none}#kfMenue button{min-height:0;min-width:0;width:auto;height:auto;line-height:1.2;box-shadow:none;margin:0}" +
    "#kfMenue .kk{display:flex;justify-content:space-between;align-items:center;font:800 14px 'JetBrains Mono',ui-monospace,monospace;letter-spacing:.06em}" +
    "#kfMenue .kk button{border:0;background:none;color:inherit;font-size:18px;cursor:pointer}" +
    "#kfMenue .kt{font:700 11px 'JetBrains Mono',ui-monospace,monospace;letter-spacing:.1em;text-transform:uppercase;opacity:.65;margin:12px 0 6px}" +
    "#kfMenue .kc{display:flex;flex-wrap:wrap;gap:6px}" +
    "#kfMenue .kc button{border:1px solid color-mix(in srgb,CanvasText 18%,transparent);background:color-mix(in srgb,CanvasText 5%,transparent);color:inherit;border-radius:10px;padding:8px 11px;font:700 13px 'JetBrains Mono',ui-monospace,monospace;cursor:pointer}" +
    "#kfMenue .kc button.an{border-color:#f5c542;box-shadow:0 0 0 1px #f5c542 inset}" +
    "#kfMenue .kh{display:flex;align-items:center;gap:10px;font:12px 'JetBrains Mono',ui-monospace,monospace;opacity:.85}" +
    "#kfMenue .kh input{flex:1;accent-color:#f5c542}" +
    "#kfMenue .kz{margin-top:12px;border:1px solid color-mix(in srgb,CanvasText 18%,transparent);background:none;color:inherit;border-radius:10px;padding:8px 12px;cursor:pointer;font:600 13px Inter,system-ui,sans-serif}";
  var knopf, menue, regler, rwert;
  function aktuell() {
    if (st.t !== "app") return st.t;
    if (hatThema) return root.getAttribute("data-thema") === "hell" ? "hell" : "dunkel";
    var t = root.getAttribute("data-theme");
    var b = appKnopf("auto"); if (b && (b.getAttribute("aria-pressed") === "true" || b.classList.contains("on") || b.classList.contains("an") || b.classList.contains("active"))) return "auto";
    if (st.zuletzt === "auto") return "auto";
    return t === "light" ? "hell" : t === "dark" ? "dunkel" : (root.getAttribute("data-look") === "dark" ? "dunkel" : "hell");
  }
  function zeigen() {
    if (!menue) return;
    var a = aktuell();
    menue.querySelectorAll(".kc button").forEach(function (b) { b.classList.toggle("an", b.dataset.k === a); });
    if (knopf) knopf.classList.toggle("an", !!VOR[st.t] || !!st.br);
  }
  function bauen() {
    if (document.getElementById("kfKnopf")) return;
    var s = document.createElement("style"); s.id = "kfCss"; s.textContent = CSS; document.head.appendChild(s);
    knopf = document.createElement("button"); knopf.type = "button"; knopf.id = "kfKnopf"; knopf.textContent = "🎨";
    knopf.title = "Farbschema"; knopf.setAttribute("aria-label", "Farbschema wählen");
    var ziel = document.querySelector(EIGEN + ", [role=group][aria-label*=arb], [role=group][aria-label*=arstell]");
    if (ziel) ziel.classList.add("kf-eigen");
    /* fester Platz per data-ziel am Script-Tag, sonst neben dem eigenen Schalter, sonst im Kopf */
    var fest = ICH && ICH.getAttribute("data-ziel"), fz = fest && fest !== "frei" && document.querySelector(fest), h = document.querySelector("header");
    if (fest === "frei") { knopf.classList.add("frei"); document.body.appendChild(knopf); }
    else if (fz) fz.appendChild(knopf);
    else if (ziel && ziel.parentNode) ziel.parentNode.insertBefore(knopf, ziel.nextSibling);
    else if (h && /flex/.test(getComputedStyle(h).display)) h.appendChild(knopf);
    else if (h) { if (getComputedStyle(h).position === "static") h.style.position = "relative"; knopf.classList.add("ecke"); h.appendChild(knopf); }
    else { knopf.classList.add("frei"); document.body.appendChild(knopf); }
    menue = document.createElement("div"); menue.id = "kfMenue"; menue.hidden = true;
    menue.innerHTML = '<div class="kk"><span>🎨 FARBSCHEMA</span><button type="button" aria-label="Schließen">✕</button></div>' +
      '<div class="kt">Schema</div><div class="kc"></div>' +
      '<div class="kt">Helligkeit</div><div class="kh"><span>dunkler</span><input type="range" min="-30" max="30" step="5"><span>heller</span><b></b></div>' +
      '<button type="button" class="kz">Zurücksetzen</button>';
    var kc = menue.querySelector(".kc");
    THEMEN.forEach(function (t) { var b = document.createElement("button"); b.type = "button"; b.dataset.k = t[0]; b.textContent = t[1]; b.onclick = function () { waehlen(t[0]); }; kc.appendChild(b); });
    regler = menue.querySelector("input"); rwert = menue.querySelector(".kh b");
    var rz = function () { rwert.textContent = (+regler.value > 0 ? "+" : "") + regler.value; };
    regler.value = st.br || 0; rz();
    regler.oninput = function () { st.br = +regler.value; rz(); speichern(); anwenden(); };
    menue.querySelector(".kk button").onclick = function () { menue.hidden = true; };
    menue.querySelector(".kz").onclick = function () { st.br = 0; regler.value = 0; rz(); waehlen("dunkel"); };
    document.body.appendChild(menue);
    knopf.onclick = function (e) { e.stopPropagation(); menue.hidden = !menue.hidden; zeigen(); };
    document.addEventListener("click", function (e) { if (!menue.hidden && !menue.contains(e.target) && e.target !== knopf) menue.hidden = true; });
    zeigen();
  }

  anwenden();
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", function () { anwenden(); bauen(); });
  else { bauen(); }
  window.addEventListener("load", anwenden);
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", function () { setTimeout(anwenden, 30); });
})();
