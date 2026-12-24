# -*- coding: utf-8 -*-
"""Bratan-Blick: holt die Werte, rechnet Ampeln und Regel-Pruefung, erzeugt index.html.

Aufruf (im Projektordner):   python werkzeug\\aktualisieren.py

Quellen (alle kostenlos, ohne Anmeldung, ohne Schluessel):
- Yahoo Finance (Chart-Schnittstelle): US-Rendite 10 Jahre (^TNX), Dollar-Index (DX-Y.NYB),
  S&P 500 (^GSPC), Bitcoin (BTC-USD), Ethereum (ETH-USD); Tageswerte, 2 Jahre.
- CoinGecko (oeffentliche Schnittstelle): aktuelle Dominanzen (/global) und Marktwerte der
  groessten Coins fuer 365 Tage. Daraus wird der Verlauf der Dominanzen geschaetzt.
Es werden keine persoenlichen Daten gesendet.
"""
import json
import statistics
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ORDNER = Path(__file__).resolve().parent.parent
ROH = ORDNER / "daten" / "roh"
ROH.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 (bratan-blick)", "Accept": "application/json"}
ANZAHL_COINS = 30          # so viele der groessten Coins bilden den geschaetzten Gesamtmarkt
CACHE_STUNDEN = 6          # CoinGecko-Verlauf so lange wiederverwenden
TAGE_CHART = 90
SMA = 20
UTC = timezone.utc


# ---------------------------------------------------------------- Abruf
def hole_json(url, versuche=6):
    warte = 20
    for n in range(versuche):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=40) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 429 and n < versuche - 1:
                print(f"   (Dienst bremst, warte {warte} s)")
                time.sleep(warte)
                warte = min(warte + 20, 90)
                continue
            raise
        except (urllib.error.URLError, TimeoutError):
            if n < versuche - 1:
                time.sleep(5)
                continue
            raise


def yahoo(symbol):
    url = ("https://query1.finance.yahoo.com/v8/finance/chart/"
           + urllib.parse.quote(symbol) + "?range=2y&interval=1d")
    r = hole_json(url)["chart"]["result"][0]
    meta = r["meta"]
    off = meta.get("gmtoffset", 0)
    reihe, kerzen = {}, {}
    q = r["indicators"]["quote"][0]
    for t, c, o, h, l in zip(r["timestamp"], q["close"], q["open"], q["high"], q["low"]):
        if c is None:
            continue
        d = (datetime.fromtimestamp(t, UTC) + timedelta(seconds=off)).date()
        reihe[d] = float(c)
        if None not in (o, h, l):
            kerzen[d] = (float(o), max(float(h), float(c)), min(float(l), float(c)))
    return dict(sorted(reihe.items())), meta.get("regularMarketTime"), kerzen


def coingecko_cache(name, url, verlauf=False):
    datei = ROH / f"cg_{name}.json"
    frisch = (datei.exists() and time.time() - datei.stat().st_mtime < CACHE_STUNDEN * 3600
              and datetime.fromtimestamp(datei.stat().st_mtime, UTC).date() == datetime.now(UTC).date())
    if frisch:
        daten = json.loads(datei.read_text(encoding="utf-8"))
        # Kurz nach Mitternacht (UTC) fehlt dem Dienst noch der Schlusswert von gestern.
        # Ein solcher Abruf wird nach 20 Minuten nicht mehr wiederverwendet.
        mitternacht = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0).timestamp() * 1000
        fehlt = verlauf and not any(p[0] == mitternacht for p in daten.get("market_caps", []))
        if not (fehlt and time.time() - datei.stat().st_mtime > 1200):
            return daten
    daten = hole_json(url)
    datei.write_text(json.dumps(daten), encoding="utf-8")
    time.sleep(4)   # oeffentliche Schnittstelle: nur wenige Abrufe je Minute
    return daten


def marktwerte(coin_id, heute, feld="market_caps", nur_schluss=False):
    """Marktwert (oder Kurs) je Tag (Tagesschluss, UTC) fuer 365 Tage."""
    d = coingecko_cache(coin_id, "https://api.coingecko.com/api/v3/coins/" + coin_id
                        + "/market_chart?vs_currency=usd&days=365&interval=daily", verlauf=True)
    aus = {}
    punkte = [p for p in d.get(feld, []) if p[1]]
    for i, (ts, v) in enumerate(punkte):
        zeit = datetime.fromtimestamp(ts / 1000, UTC)
        if i == len(punkte) - 1 and nur_schluss:
            break
        if i == len(punkte) - 1:
            # letzter Punkt = jetzt. Kurz nach Mitternacht (UTC) fehlt der Schluss von
            # gestern noch: dann steht der Jetzt-Wert fuer gestern.
            tag = heute if (heute - timedelta(days=1)) in aus else heute - timedelta(days=1)
        else:
            tag = (zeit - timedelta(days=1)).date()   # 00:00 Uhr = Schluss des Vortags
        aus[tag] = float(v)
    return aus


# ---------------------------------------------------------------- Rechnen
def kalender(reihe, bis=None):
    """Luecken (Wochenende, Feiertag) mit dem letzten Wert fuellen."""
    tage = sorted(reihe)
    aus, d, letzter = {}, tage[0], None
    ende = bis or tage[-1]
    while d <= ende:
        if d in reihe:
            letzter = reihe[d]
        aus[d] = letzter
        d += timedelta(days=1)
    return aus


def schwelle(voll):
    tage = sorted(voll)
    aend = [abs(voll[t] / voll[t - timedelta(days=7)] - 1)
            for t in tage[7:] if voll[t - timedelta(days=7)]]
    return 0.5 * statistics.median(aend)


def schnitt(voll, t, n=SMA):
    werte = [voll.get(t - timedelta(days=k)) for k in range(n)]
    if any(w is None for w in werte):
        return None
    return sum(werte) / n


def richtung(voll, t, thr):
    """+1 steigt, -1 faellt, 0 seitwaerts, None = zu wenig Daten."""
    alt = voll.get(t - timedelta(days=7))
    s = schnitt(voll, t)
    if alt is None or s is None:
        return None
    a = voll[t] / alt - 1
    if a > thr and voll[t] > s:
        return 1
    if a < -thr and voll[t] < s:
        return -1
    return 0


# ---------------------------------------------------------------- Texte
def zahl(x, stellen=2):
    s = f"{x:,.{stellen}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def mit_vz(x, stellen=2):
    return ("+" if x > 0 else "−" if x < 0 else "±") + zahl(abs(x), stellen)


def tag_text(d):
    return d.strftime("%d.%m.%Y")


WORT = {1: "steigt", -1: "fällt", 0: "seitwärts"}

CHARTS = {
    "us10y": dict(
        titel="US-Anleihen", unter="Rendite der 10-jährigen US-Staatsanleihe (US10Y)",
        art="punkte", stellen=2, einheit=" %", wirkung=-1, ziel="Bitcoin",
        satz={1: "Die US-Rendite steigt: Sichere Anleihen bringen mehr Zins, nach seiner Regel schlecht für Bitcoin.",
              -1: "Die US-Rendite fällt: Sichere Anleihen bringen weniger Zins, nach seiner Regel gut für Bitcoin.",
              0: "Die US-Rendite bewegt sich kaum: kein klares Zeichen."}),
    "dxy": dict(
        titel="Dollar-Index", unter="Stärke des US-Dollars gegen andere Währungen (DXY)",
        art="prozent", stellen=2, einheit="", wirkung=-1, ziel="Bitcoin",
        satz={1: "Der Dollar wird stärker: nach seiner Regel schlecht für Bitcoin.",
              -1: "Der Dollar wird schwächer: nach seiner Regel gut für Bitcoin.",
              0: "Der Dollar bewegt sich kaum: kein klares Zeichen."}),
    "spx": dict(
        titel="S&P 500", unter="Die 500 größten US-Aktien",
        art="prozent", stellen=0, einheit="", wirkung=1, ziel="Bitcoin",
        satz={1: "US-Aktien steigen: Anleger gehen ins Risiko, nach seiner Regel gut für Bitcoin.",
              -1: "US-Aktien fallen: nach seiner Regel zieht das Bitcoin mit nach unten.",
              0: "US-Aktien bewegen sich kaum: kein klares Zeichen."}),
    "usdt": dict(
        titel="USDT-Dominanz", unter="Anteil des Dollar-Coins Tether am ganzen Krypto-Markt",
        art="punkte", stellen=2, einheit=" %", wirkung=-1, ziel="Bitcoin",
        satz={1: "USDT-Dominanz steigt: Geld fließt in Dollar-Coins, nach seiner Regel schlecht für Bitcoin.",
              -1: "USDT-Dominanz fällt: Geld fließt aus Dollar-Coins zurück in Coins, nach seiner Regel gut für Bitcoin.",
              0: "USDT-Dominanz bewegt sich kaum: kein klares Zeichen."}),
    "usdc": dict(
        titel="USDC-Dominanz", unter="Anteil des Dollar-Coins USDC",
        art="punkte", stellen=2, einheit=" %", wirkung=-1, ziel="Bitcoin",
        satz={1: "USDC-Dominanz steigt: bestätigt die Flucht in Dollar-Coins.",
              -1: "USDC-Dominanz fällt: Geld verlässt die Dollar-Coins.",
              0: "USDC-Dominanz bewegt sich kaum."}),
    "btcd": dict(
        titel="Bitcoin-Dominanz", unter="Anteil von Bitcoin am ganzen Krypto-Markt",
        art="punkte", stellen=2, einheit=" %", wirkung=-1, ziel="andere Coins",
        satz={1: "Bitcoin-Dominanz steigt: Geld sammelt sich in Bitcoin, nach seiner Regel schlecht für die anderen Coins.",
              -1: "Bitcoin-Dominanz fällt: Geld wandert in andere Coins, nach seiner Regel gut für die anderen Coins.",
              0: "Bitcoin-Dominanz bewegt sich kaum: kein klares Zeichen für die anderen Coins."}),
    "btc": dict(
        titel="Bitcoin", unter="Kurs in US-Dollar",
        art="prozent", stellen=0, einheit=" $", wirkung=1, ziel="Bitcoin",
        satz={1: "Bitcoin steigt und liegt über seinem Durchschnitt: der Kurs selbst bestätigt nach oben.",
              -1: "Bitcoin fällt und liegt unter seinem Durchschnitt: der Kurs selbst bestätigt nach unten.",
              0: "Bitcoin läuft seitwärts: der Kurs selbst gibt kein klares Zeichen."}),
    "eth": dict(
        titel="Ethereum", unter="Kurs in US-Dollar",
        art="prozent", stellen=0, einheit=" $", wirkung=1, ziel="Ethereum",
        satz={1: "Ethereum steigt und liegt über seinem Durchschnitt.",
              -1: "Ethereum fällt und liegt unter seinem Durchschnitt.",
              0: "Ethereum läuft seitwärts."}),
}


def kachel(kennung, reihe, stand_text, geschaetzt=False, kerzen=None):
    c = CHARTS[kennung]
    voll = kalender(reihe)
    tage = sorted(reihe)
    letzter = tage[-1]
    wert = reihe[letzter]
    vortag = reihe[tage[-2]]
    woche = voll[letzter - timedelta(days=7)]
    thr = schwelle(voll)
    r = richtung(voll, letzter, thr)
    if c["art"] == "punkte":
        d1 = mit_vz(wert - vortag, 2) + " Punkte"
        d7 = mit_vz(wert - woche, 2) + " Punkte"
    else:
        d1 = mit_vz((wert / vortag - 1) * 100, 1) + " %"
        d7 = mit_vz((wert / woche - 1) * 100, 1) + " %"
    urteil = r * c["wirkung"]
    ampel = {1: "gut", -1: "schlecht", 0: "neutral"}[urteil]
    ampel_text = "neutral" if urteil == 0 else f"{ampel} für {c['ziel']}"
    # ganzer Verlauf, nur echte Tage (ohne aufgefuellte Wochenenden)
    punkte = []
    for t in tage:
        p = [t.isoformat(), round(reihe[t], 4), round(schnitt(voll, t) or 0, 4) or None]
        if kerzen is not None:
            o, h, l = kerzen.get(t, (reihe[t],) * 3)
            p += [round(o, 4), round(h, 4), round(l, 4)]
        punkte.append(p)
    s = schnitt(voll, letzter)
    return dict(
        id=kennung, titel=c["titel"], unter=c["unter"],
        wert=zahl(wert, c["stellen"]) + c["einheit"],
        d1=d1, d1r=(wert > vortag) - (wert < vortag),
        d7=d7, d7r=(wert > woche) - (wert < woche),
        trend=WORT[r], ampel=ampel, ampel_text=ampel_text, satz=c["satz"][r],
        schwelle=zahl(thr * 100, 1), schnitt=zahl(s, c["stellen"]) + c["einheit"],
        ueber="über" if wert > s else "unter",
        stand=stand_text, geschaetzt=geschaetzt, stellen=c["stellen"],
        thr=thr, wirkung=c["wirkung"], ziel=c["ziel"], art=c["art"],
        saetze={str(k): v for k, v in c["satz"].items()},
        einheit=c["einheit"], punkte=punkte)


# ---------------------------------------------------------------- Regel-Pruefung
def pruefe(kennung, reihe, ziel, name_ziel):
    """Wie oft lief das Ziel (Bitcoin/Ethereum) nach einem Signal so, wie die Regel sagt?"""
    c = CHARTS[kennung]
    voll = kalender(reihe)
    thr = schwelle(voll)
    ziel_voll = kalender(ziel)
    tage = [t for t in sorted(voll) if t in ziel_voll]
    echte = set(reihe)
    sig = []
    for t in tage:
        r = richtung(voll, t, thr) if t in echte else None
        sig.append(r or 0)
    zeilen = []
    for chart_r in (1, -1):
        vorhersage = chart_r * c["wirkung"]      # +1: Ziel soll steigen
        zeile = dict(
            chart=c["titel"], wenn=WORT[chart_r],
            dann=f"{name_ziel} {'steigt' if vorhersage > 0 else 'fällt'}", fenster=[])
        for h in (7, 30):
            n_tage = len(tage) - h
            ausgang = []
            for i in range(n_tage):
                a, b = ziel_voll[tage[i]], ziel_voll[tage[i] + timedelta(days=h)]
                ausgang.append(1 if (b > a) == (vorhersage > 0) and b != a else 0)
            marke = [1 if sig[i] == chart_r else 0 for i in range(n_tage)]
            n = sum(marke)
            if n == 0:
                zeile["fenster"].append(dict(h=h, n=0))
                continue
            treffer = sum(m * a for m, a in zip(marke, ausgang)) / n
            ohnehin = sum(ausgang) / n_tage
            # Verschiebe-Test: Signale gegen den Kurs verschieben. Wie oft waere die
            # Trefferquote durch Zufall mindestens so hoch?
            besser, anz = 0, 0
            for k in range(30, n_tage - 30):
                t2 = sum(marke[(i - k) % n_tage] * ausgang[i] for i in range(n_tage)) / n
                anz += 1
                besser += t2 >= treffer
            p = besser / anz if anz else 1
            diff = (treffer - ohnehin) * 100
            if n < 30:
                urteil, klasse = "zu wenige Fälle", "neutral"
            elif diff >= 5 and p < 0.05:
                urteil, klasse = "besser als Zufall", "gut"
            elif diff <= -5 and p > 0.95:
                urteil, klasse = "schlechter als Zufall", "schlecht"
            else:
                urteil, klasse = "wie Zufall", "neutral"
            zeile["fenster"].append(dict(
                h=h, n=n, treffer=round(treffer * 100), ohnehin=round(ohnehin * 100),
                urteil=urteil, klasse=klasse, p=round(p, 3)))
        zeilen.append(zeile)
    return zeilen, tage[0], tage[-1]


def gleicher_tag(dom, kurs):
    tage = sorted(set(dom) & set(kurs))
    paare = []
    for a, b in zip(tage, tage[1:]):
        if (b - a).days == 1:
            paare.append((dom[b] / dom[a] - 1, kurs[b] / kurs[a] - 1))
    faellt = [p for p in paare if p[1] < 0]
    steigt = [p for p in paare if p[1] > 0]
    x = [p[0] for p in paare]
    y = [p[1] for p in paare]
    return dict(
        tage=len(paare),
        btc_faellt_dom_steigt=round(100 * sum(1 for p in faellt if p[0] > 0) / len(faellt)),
        btc_steigt_dom_faellt=round(100 * sum(1 for p in steigt if p[0] < 0) / len(steigt)),
        korrelation=zahl(statistics.correlation(x, y), 2))


# ---------------------------------------------------------------- Hauptteil
def schreibe_seite(daten):
    vorlage = (ORDNER / "werkzeug" / "vorlage.html").read_text(encoding="utf-8")
    eingebettet = json.dumps(daten, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    (ORDNER / "index.html").write_text(vorlage.replace("__DATEN__", eingebettet), encoding="utf-8")


def main():
    if "--nur-seite" in sys.argv:      # Seite aus den zuletzt geholten Daten neu bauen
        schreibe_seite(json.loads((ORDNER / "daten" / "daten.json").read_text(encoding="utf-8")))
        print("Seite aus daten/daten.json neu gebaut (keine neuen Werte geholt).")
        return
    jetzt = datetime.now().astimezone()
    heute = datetime.now(UTC).date()
    print("1/4 Yahoo Finance: Rendite, Dollar-Index, S&P 500, Bitcoin, Ethereum")
    y = {}
    for kennung, symbol in (("us10y", "^TNX"), ("dxy", "DX-Y.NYB"), ("spx", "^GSPC"),
                            ("btc", "BTC-USD"), ("eth", "ETH-USD")):
        y[kennung], zeit, y[kennung + "_kerzen"] = yahoo(symbol)
        y[kennung + "_zeit"] = zeit
        print(f"   {symbol}: {len(y[kennung])} Tage bis {max(y[kennung])}")

    print("2/4 CoinGecko: aktuelle Dominanzen")
    glob = hole_json("https://api.coingecko.com/api/v3/global")["data"]
    dom_jetzt = glob["market_cap_percentage"]
    gesamt_jetzt = glob["total_market_cap"]["usd"]
    glob_zeit = datetime.fromtimestamp(glob["updated_at"], UTC).astimezone()
    time.sleep(3)

    print(f"3/4 CoinGecko: Marktwerte der {ANZAHL_COINS} größten Coins (kann einige Minuten dauern)")
    liste = coingecko_cache("liste", "https://api.coingecko.com/api/v3/coins/markets"
                            "?vs_currency=usd&order=market_cap_desc&per_page=%d&page=1" % ANZAHL_COINS)
    ids = [c["id"] for c in liste]
    for pflicht in ("bitcoin", "tether", "usd-coin"):
        if pflicht not in ids:
            ids.append(pflicht)
    mw = {}
    for i, cid in enumerate(ids, 1):
        mw[cid] = marktwerte(cid, heute)
        print(f"   {i}/{len(ids)} {cid}")
    # Yahoo liefert den gerade beendeten Tag kurz nach Mitternacht (UTC) manchmal leer:
    # fehlende Tage bei Bitcoin und Ethereum aus CoinGecko ergaenzen.
    for k, cid in (("btc", "bitcoin"), ("eth", "ethereum")):
        # 1. echte Tagesschluesse aus CoinGecko ergaenzen, 2. fehlt gestern dann immer noch,
        #    steht der Jetzt-Wert fuer gestern (wie bei den Dominanzen).
        for t, v in marktwerte(cid, heute, "prices", nur_schluss=True).items():
            if t not in y[k] and t < heute:
                y[k][t] = v
        gestern = heute - timedelta(days=1)
        if gestern not in y[k] and heute in y[k]:
            y[k][gestern] = y[k].pop(heute)
            if heute in y[k + "_kerzen"]:
                y[k + "_kerzen"][gestern] = y[k + "_kerzen"].pop(heute)
        y[k] = dict(sorted(y[k].items()))
    heute = max(mw["bitcoin"])        # letzter Tag der Krypto-Reihen
    summe_jetzt = sum(m.get(heute, 0) for m in mw.values())
    abdeckung = summe_jetzt / gesamt_jetzt
    faktor = 1 / abdeckung
    dom = {"usdt": {}, "usdc": {}, "btcd": {}}
    coin = {"usdt": "tether", "usdc": "usd-coin", "btcd": "bitcoin"}
    for t in sorted(mw["bitcoin"]):
        gesamt = faktor * sum(m.get(t, 0) for m in mw.values())
        for k, cid in coin.items():
            if mw[cid].get(t):
                dom[k][t] = 100 * mw[cid][t] / gesamt
    # heutiger Wert: die echte Zahl des Dienstes, nicht die Schaetzung
    dom["usdt"][heute] = dom_jetzt["usdt"]
    dom["usdc"][heute] = dom_jetzt["usdc"]
    dom["btcd"][heute] = dom_jetzt["btc"]
    print(f"   Die {len(ids)} Coins decken {abdeckung * 100:.1f} % des Gesamtmarkts ab")

    print("4/4 Rechnen und Seite schreiben")

    def boerse(k):
        z = datetime.fromtimestamp(y[k + "_zeit"], UTC).astimezone()
        return "Stand " + z.strftime("%d.%m.%Y, %H:%M") + " Uhr"

    krypto_stand = "Stand " + glob_zeit.strftime("%d.%m.%Y, %H:%M") + " Uhr"
    k_usdt = kachel("usdt", dom["usdt"], krypto_stand, True)
    k_usdt["neben"] = kachel("usdc", dom["usdc"], krypto_stand, True)
    k_btc = kachel("btc", y["btc"], boerse("btc"), kerzen=y["btc_kerzen"])
    k_btc["neben"] = kachel("eth", y["eth"], boerse("eth"), kerzen=y["eth_kerzen"])
    kacheln = [
        kachel("us10y", y["us10y"], boerse("us10y"), kerzen=y["us10y_kerzen"]),
        kachel("dxy", y["dxy"], boerse("dxy"), kerzen=y["dxy_kerzen"]),
        kachel("spx", y["spx"], boerse("spx"), kerzen=y["spx_kerzen"]),
        k_usdt,
        kachel("btcd", dom["btcd"], krypto_stand, True),
        k_btc,
    ]
    for n, k in enumerate(kacheln, 1):
        k["nr"] = n
    rot = sum(k["ampel"] == "schlecht" for k in kacheln)
    gelb = sum(k["ampel"] == "neutral" for k in kacheln)
    gruen = sum(k["ampel"] == "gut" for k in kacheln)

    pruefung = []
    for kennung, reihe, ziel, name, jahre in (
            ("us10y", y["us10y"], y["btc"], "Bitcoin", "2 Jahre"),
            ("dxy", y["dxy"], y["btc"], "Bitcoin", "2 Jahre"),
            ("spx", y["spx"], y["btc"], "Bitcoin", "2 Jahre"),
            ("usdt", dom["usdt"], y["btc"], "Bitcoin", "1 Jahr"),
            ("usdc", dom["usdc"], y["btc"], "Bitcoin", "1 Jahr"),
            ("btcd", dom["btcd"], y["eth"], "Ethereum", "1 Jahr")):
        zeilen, von, bis = pruefe(kennung, reihe, ziel, name)
        pruefung.append(dict(chart=CHARTS[kennung]["titel"], dauer=jahre,
                             von=tag_text(von), bis=tag_text(bis), zeilen=zeilen))

    daten = dict(
        stand=jetzt.strftime("%d.%m.%Y, %H:%M") + " Uhr",
        kacheln=kacheln,
        summe=dict(rot=rot, gelb=gelb, gruen=gruen),
        pruefung=pruefung,
        gleicher_tag=gleicher_tag(dom["usdt"], y["btc"]),
        abdeckung=zahl(abdeckung * 100, 0),
        anzahl_coins=len(ids),
        sma=SMA, tage_chart=TAGE_CHART)

    (ORDNER / "daten" / "daten.json").write_text(
        json.dumps(daten, ensure_ascii=False, indent=1), encoding="utf-8")
    schreibe_seite(daten)
    print(f"Fertig: {rot} rot, {gelb} gelb, {gruen} grün. Seite: {ORDNER / 'index.html'}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
