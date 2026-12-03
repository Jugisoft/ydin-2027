"""Rakentaa julkaistavan sivuston (site/): index.html = Koti, pelaajat.html = Pelaajat.
Lähteet: data/out (pesistulokset.fi stats-tool + otteluluettelo) ja data/seuranta/seuranta.json
(Jarvis-seurannan vienti: siirrot, pelinjohtajat, huhut, tilannekatsaus).
Ajo: python -m ydin.sivu
Sarjapisteet: 2–0-voitto 3 p, 1–0-voitto 2 p, kotiutuskilpailu- tai supervuoroparivoitto 2 p ja -tappio 1 p
(täsmää pesistulokset.fi:n viralliseen runkosarjataulukkoon 2026)."""
import collections, json, re, sys, os

JUURI = os.path.join(os.path.dirname(__file__), "..")
OUT = os.path.join(JUURI, "data", "out")
SEURANTA = os.path.join(JUURI, "data", "seuranta", "seuranta.json")
WEB = os.path.join(JUURI, "web")
SITE = os.path.join(JUURI, "site")
KAUSI = 2026

def lue(n):
    with open(os.path.join(OUT, n), encoding="utf-8") as f:
        return json.load(f)

def tulos(t):
    """'1-2k (…)' -> (koti_jaksot, vieras_jaksot, lisä) ; lisä '' / 's' / 'k'"""
    h = t.split()[0].lower()
    lisa = h[-1] if h[-1] in "sk" else ""
    a, b = map(int, re.sub("[sk]", "", h).split("-"))
    return a, b, lisa

def pisteet(a, b, lisa):
    """-> (voittajan pisteet, häviäjän pisteet)"""
    if lisa:
        return 2, 1
    return (3, 0) if max(a, b) == 2 else (2, 0)

def koti_data(vientipolku=SEURANTA):
    tiimit = {}
    for ph in ("runko", "jatko_ylempi", "jatko_alempi"):
        for t in lue(f"joukkueet_{KAUSI}_{ph}.json"):
            tiimit[t["id"]] = {"lyh": t["lyhenne"], "nimi": t["nimi"]}
    ott = sorted(lue(f"ottelut_{KAUSI}.json"), key=lambda m: m["pvm"])

    # sarjataulukko ja vire (runkosarja)
    S = collections.defaultdict(lambda: {"O": 0, "V": 0, "H": 0, "P": 0, "vire": []})
    for m in ott:
        if m["vaihe"] != 1 or not m["tulos"]:
            continue
        a, b, lisa = tulos(m["tulos"])
        w, l = (m["koti"], m["vieras"]) if a > b else (m["vieras"], m["koti"])
        pw, pl = pisteet(a, b, lisa)
        for t, v, p in ((w, 1, pw), (l, 0, pl)):
            s = S[t]; s["O"] += 1; s["V"] += v; s["H"] += 1 - v; s["P"] += p
            vast = l if t == w else w
            s["vire"].append({"v": v, "p": p, "vs": tiimit[vast]["lyh"], "t": m["tulos"].split()[0], "pvm": m["pvm"][:10],
                              "koti": t == m["koti"]})
    jr = {t["id"]: t for t in lue(f"joukkueet_{KAUSI}_runko.json")}
    taulukko = []
    for t, s in S.items():
        j = jr[t]
        taulukko.append({"id": t, **tiimit[t], "O": s["O"], "V": s["V"], "H": s["H"], "P": s["P"],
                         "vire": s["vire"][-5:], "pistekulku": [x["p"] for x in s["vire"]],
                         "juoksut": j["runs"], "paastetyt": j["runs_opponent"],
                         "kotiutus": j["kotiutus%"], "torjunta": j["torjunta%"], "KL%": j["KL%"],
                         "j1": [j["runs_p0"], j["runs_p0_opponent"]], "j2": [j["runs_p1"], j["runs_p1_opponent"]],
                         "vapaat": j["walks"], "harhaheitot": j["wild_throws"],
                         "vapaat_v": j["walks_opponent"], "KLpesat": [j.get(f"KL%{n}") for n in range(4)],
                         # pesät: [oma KL, oma KLY, vastustajan KL, vastustajan KLY] lähtöpesittäin 0–3
                         "pesat": [[j[f"pe_total_b{n}"], j[f"pe_tries_b{n}"], j[f"pe_total_b{n}_opponent"], j[f"pe_tries_b{n}_opponent"]] for n in range(4)]})
    taulukko.sort(key=lambda x: (-x["P"], -x["V"]))

    # pudotuspelit ja karsinnat
    pudotus = []
    for nimi, ms, w in kierrokset(ott):
        x, y = sorted({ms[0]["koti"], ms[0]["vieras"]}, key=lambda t: -w[t])
        pudotus.append({"kierros": nimi, "a": tiimit[x]["lyh"], "b": tiimit[y]["lyh"], "wa": w[x], "wb": w[y],
                        "ottelut": [{"pvm": m["pvm"][:10], "koti": tiimit[m["koti"]]["lyh"], "vieras": tiimit[m["vieras"]]["lyh"], "t": m["tulos"]} for m in ms]})

    # pelaajat (runkosarja + koko kausi)
    def pel(ph):
        return [{k: p[k] for k in ("id", "nimi", "joukkue", "O", "K", "L", "T", "YHT", "KL", "KLY", "KL%")} for p in lue(f"pelaajat_{KAUSI}_{ph}.json")]
    pelaajat = pel("runko")
    for p in pelaajat:
        p["jk"] = tiimit.get(p.pop("joukkue"), {}).get("lyh", "?")

    with open(vientipolku, encoding="utf-8") as f:
        V = json.load(f)
    meta = lue(f"meta_{KAUSI}.json")
    kuvat = lue_kuvat()
    # Siirtopörssi: siirroissa mainittujen pelaajien kauden 2026 runkosarja (nimellä) + joukkueiden YHT 2026
    kaikki_p = {}
    for p in lue(f"pelaajat_{KAUSI}_runko.json"):
        kaikki_p.setdefault(p["nimi"], p)
    tlyh = {t["id"]: t["lyhenne"] for t in lue(f"joukkueet_{KAUSI}_runko.json")}
    pstat = {}
    for r in V.get("siirrot", []):
        p = kaikki_p.get(r[1])
        if p:
            pstat[r[1]] = [p["id"], tlyh.get(p["joukkue"], "?"), p["O"], p["YHT"], p["KL%"], p["K"], p["L"], p["T"], kuvat["pelaajat"].get(str(p["id"]))]
    jyht = collections.Counter()
    for p in lue(f"pelaajat_{KAUSI}_runko.json"):
        jyht[tlyh.get(p["joukkue"], "?")] += p["YHT"]
    return {"kausi": KAUSI, "paivitetty": meta["paivitetty"], "taulukko": taulukko, "pudotus": pudotus,
            "pelaajat": pelaajat, "vault": V,
            "kuvat": {str(p["id"]): kuvat["pelaajat"].get(str(p["id"])) for p in pelaajat if kuvat["pelaajat"].get(str(p["id"]))},
            "logot": kuvat["logot"], "jhist": joukkuehistoria(), "pstat": pstat, "jyht": dict(jyht)}

KIERROSNIMET = {2: ["Puolivälierä"] * 4 + ["Välierä"] * 2 + ["Pronssiottelu", "Loppuottelu"], 3: ["Putoamiskarsinta", "Superpesis-karsinta"]}

def kierrokset(ott):
    """Pudotuspeli- ja karsintasarjat aikajärjestyksessä: [(kierroksen nimi, ottelut, voittolaskuri joukkueittain)]."""
    g = collections.defaultdict(list)
    for m in sorted(ott, key=lambda m: m["pvm"]):
        if m["vaihe"] in (2, 3) and m["tulos"]:
            g[(m["vaihe"], frozenset([m["koti"], m["vieras"]]))].append(m)
    laskuri, sarjat = collections.Counter(), []
    for (v, _), ms in sorted(g.items(), key=lambda x: x[1][0]["pvm"]):
        w = collections.Counter({ms[0]["koti"]: 0, ms[0]["vieras"]: 0})
        for m in ms:
            a, b, _l = tulos(m["tulos"]); w[m["koti"] if a > b else m["vieras"]] += 1
        i = laskuri[v]; laskuri[v] += 1
        sarjat.append((KIERROSNIMET[v][i] if i < len(KIERROSNIMET[v]) else f"Vaihe {v}", ms, w))
    return sarjat

def joukkuehistoria():
    h = {}
    for kausi in range(KAUSI - 10, KAUSI + 1):
        try:
            h[kausi] = lue(f"joukkuehistoria_{kausi}.json")["joukkueet"]
        except FileNotFoundError:
            pass
    return h

def pelaajat_data():
    tm = {}
    for ph in ("runko", "jatko_ylempi", "jatko_alempi"):
        for t in lue(f"joukkueet_{KAUSI}_{ph}.json"):
            tm[t["id"]] = t["lyhenne"]
    keys = ["O", "K", "L", "T", "KL", "KLY", "KL0", "KLY0", "KL1", "KLY1", "KL2", "KLY2", "KL3", "KLY3", "LV", "LY", "TY"]
    vaiheet = {}
    for ph in ("runko", "jatko_ylempi", "jatko_alempi"):
        try:
            rivit = lue(f"pelaajat_{KAUSI}_{ph}.json")
        except FileNotFoundError:
            continue
        vaiheet[ph] = [[p["id"], p["nimi"], tm.get(p["joukkue"], "?")] + [p[k] for k in keys] for p in rivit]
    nykyiset = {str(r[0]) for v in vaiheet.values() for r in v}
    kuvat = lue_kuvat()
    historia = {}
    for kausi in range(KAUSI - 10, KAUSI + 1):
        try:
            h = lue(f"historia_{kausi}.json")
        except FileNotFoundError:
            continue
        historia[kausi] = {laji: {pid: r for pid, r in h[laji].items() if pid in nykyiset} for laji in ("runko", "kaikki")}
    return {"kausi": KAUSI, "paivitetty": lue(f"meta_{KAUSI}.json")["paivitetty"], "kentat": ["id", "nimi", "jk"] + keys, "vaiheet": vaiheet,
            "lyontipohja": lyontipohja(),
            "historia": historia, "hkentat": ["jk"] + HKENTAT,
            "kuvat": {pid: u for pid, u in kuvat["pelaajat"].items() if pid in nykyiset}, "logot": kuvat["logot"]}

# Lyöntiprofiili (6.11.2026): pelaajakortti lukee lyonnit_<kausi>/p<id>.json (sama data kuin KPL Keskuksen Minun pelini).
# Tilanne kärkietenijän mukaan: 0 = 0-tilanne (nollatilanne), 1 = kärki ykkösellä, 2 = kakkosella (1–2 mukaan lukien), T = kolmosella.
KANSIO = {0: 0, 1: 1, 2: 2, 4: 2, 3: 3, 5: 3, 6: 3, 7: 3}
ONNISTUI, LAITON = {0, 1, 6}, 2

def lyontipohja(kausi=KAUSI):
    """Sarjan vertailuluvut: [vaihe 0/1][kansio 0–3][palot 0–2][lyönti 1–3 → 0–2] = [lyönnit, onnistuneet, laittomat, takapalot]."""
    import glob
    P = [[[[[0, 0, 0, 0] for _ in range(3)] for _ in range(3)] for _ in range(4)] for _ in range(2)]
    for f in glob.glob(os.path.join(OUT, f"lyonnit_{kausi}", "p*.json")):
        with open(f, encoding="utf-8") as h:
            for x, y, t, palot, lyonti, tulos, vaihe, *muut in json.load(h)["l"]:
                if not 1 <= lyonti <= 3 or t not in KANSIO:
                    continue
                c = P[min(vaihe, 1)][KANSIO[t]][min(palot, 2)][lyonti - 1]
                c[0] += 1; c[1] += tulos in ONNISTUI; c[2] += tulos == LAITON; c[3] += bool(muut and muut[0])
    return P

def kopioi_lyonnit(kausi=KAUSI):
    import shutil
    lahde = os.path.join(OUT, f"lyonnit_{kausi}")
    if os.path.isdir(lahde):
        shutil.copytree(lahde, os.path.join(SITE, f"lyonnit_{kausi}"), dirs_exist_ok=True)

def _tiimit():
    tm = {}
    for ph in ("runko", "jatko_ylempi", "jatko_alempi"):
        try:
            for t in lue(f"joukkueet_{KAUSI}_{ph}.json"):
                tm[t["id"]] = t["lyhenne"]
        except FileNotFoundError:
            pass
    return tm

def _otteluittain():
    """Kaikkien vaiheiden ottelukohtaiset rivit: (pelaajarivit, joukkuerivit)."""
    P, J = [], []
    for ph in ("runko", "jatko_ylempi", "jatko_alempi"):
        try:
            d = lue(f"otteluittain_{KAUSI}_{ph}.json")
        except FileNotFoundError:
            continue
        P += d["pelaajat"]; J += d["joukkueet"]
    return P, J

def _nimet():
    n = {}
    for kausi in range(KAUSI - 10, KAUSI + 1):
        try:
            n.update({int(k): v for k, v in lue(f"historia_{kausi}.json")["nimet"].items() if v})
        except FileNotFoundError:
            pass
    for ph in ("runko", "jatko_ylempi", "jatko_alempi"):
        try:
            n.update({p["id"]: p["nimi"] for p in lue(f"pelaajat_{KAUSI}_{ph}.json") if p.get("nimi")})
        except FileNotFoundError:
            pass
    return n

def _i(v):
    return int(v or 0)

def ottelut_data():
    """Ottelut-sivu: kaikki runkosarjan, pudotuspelien ja karsintojen ottelut + ottelukohtaiset joukkue- ja pelaajaluvut.
    Joukkue per ottelu: [juoksut, KL, KLY, KL3, KLY3, K, vapaat, harhaheitot].
    Pelaaja per ottelu: [id, joukkue, K, L, T, KL, KLY, lyöntivuorot]."""
    tm = _tiimit(); tn = {}
    for ph in ("runko", "jatko_ylempi", "jatko_alempi"):
        try:
            tn.update({t["lyhenne"]: t["nimi"] for t in lue(f"joukkueet_{KAUSI}_{ph}.json")})
        except FileNotFoundError:
            pass
    ott = [m for m in lue(f"ottelut_{KAUSI}.json") if m["vaihe"] in (1, 2, 3) and m["tulos"]]
    kier = {}
    for nimi, ms, _w in kierrokset(ott):
        for n, m in enumerate(ms, 1):
            kier[m["id"]] = f"{nimi} · {n}. ottelu"
    P, J = _otteluittain()
    jo = collections.defaultdict(dict)
    for r in J:
        jo[r["match_id"]][r["team_id"]] = [_i(r.get(k)) for k in ("runs", "pe_total", "pe_tries_total", "pe_total_b3", "pe_tries_b3", "homeruns", "walks", "wild_throws")]
    pe = collections.defaultdict(list); kaytetyt = set()
    for r in P:
        rivi = [r["player_id"], r["team_id"]] + [_i(r.get(k)) for k in ("homeruns", "scorings", "runs", "batpe_total_succeeded", "batpe_total_tries", "turns_at_bat")]
        if any(rivi[2:]):
            pe[r["match_id"]].append(rivi); kaytetyt.add(r["player_id"])
    nimet = _nimet(); kuvat = lue_kuvat()
    ottelut = [[m["id"], m["pvm"], m["vaihe"], m["koti"], m["vieras"], m["tulos"], kier.get(m["id"], "")] for m in sorted(ott, key=lambda m: m["pvm"])]
    return {"kausi": KAUSI, "paivitetty": lue(f"meta_{KAUSI}.json")["paivitetty"], "tiimit": {str(k): v for k, v in tm.items()}, "tnimet": tn,
            "ottelut": ottelut, "joukkueet": {str(k): {str(t): v for t, v in d.items()} for k, d in jo.items()},
            "pelaajat": {str(k): v for k, v in pe.items()}, "nimet": {str(p): nimet.get(p, "?") for p in kaytetyt},
            "kuvat": {str(p): kuvat["pelaajat"][str(p)] for p in kaytetyt if str(p) in kuvat["pelaajat"]}, "logot": kuvat["logot"]}

def tulostaulut_data(haku_idt):
    """Tulostaulut: pelaajat (runkosarja, koko kausi, kaudet yhteensä), ottelukohtaiset ennätykset ja joukkueet."""
    tm = _tiimit(); nimet = _nimet(); kuvat = lue_kuvat()
    K = ["O", "K", "L", "T", "KL", "KLY", "KL0", "KLY0", "KL1", "KLY1", "KL2", "KLY2", "KL3", "KLY3"]
    def rivi(pid, jk, d):
        return [pid, nimet.get(pid, "?"), jk] + [d[k] for k in K]
    runko = [rivi(p["id"], tm.get(p["joukkue"], "?"), p) for p in lue(f"pelaajat_{KAUSI}_runko.json")]
    summa = {}
    for ph in ("runko", "jatko_ylempi", "jatko_alempi"):
        try:
            rr = lue(f"pelaajat_{KAUSI}_{ph}.json")
        except FileNotFoundError:
            continue
        for p in rr:
            if p["id"] not in summa:
                summa[p["id"]] = {"jk": tm.get(p["joukkue"], "?"), **{k: 0 for k in K}}
            for k in K:
                summa[p["id"]][k] += p[k]
    kausi = [rivi(pid, d["jk"], d) for pid, d in summa.items()]
    kaudet, ura = [], {}
    for k in range(KAUSI - 10, KAUSI + 1):
        try:
            h = lue(f"historia_{k}.json")
        except FileNotFoundError:
            continue
        kaudet.append(k)
        for pid, r in h["kaikki"].items():
            pid = int(pid); u = ura.setdefault(pid, {"jk": r[0], "kaudet": 0, **{x: 0 for x in K}})
            u["jk"] = r[0]; u["kaudet"] += 1
            for x, v in zip(HKENTAT, r[1:]):
                u[x] += v
    ura_r = [rivi(pid, d["jk"], d) + [d["kaudet"]] for pid, d in ura.items()]
    P, J = _otteluittain()
    ott = {m["id"]: m for m in lue(f"ottelut_{KAUSI}.json")}
    yksi = []
    for r in P:
        m = ott.get(r["match_id"])
        if not m or m["vaihe"] not in (1, 2, 3):
            continue
        v = [_i(r.get(k)) for k in ("homeruns", "scorings", "runs", "batpe_total_succeeded", "batpe_total_tries")]
        yksi.append([r["player_id"], nimet.get(r["player_id"], "?"), tm.get(r["team_id"], "?"), tm.get(r["opponent_team_id"], "?"), r["match_id"], m["pvm"][:10], m["vaihe"]] + v)
    # Kunkin luokan kärki valmiiksi: 10 parasta + rajalla oleva tasapisteryhmä, jos se mahtuu (enintään 15 riviä).
    # Muuten ryhmä jätetään pois ja sivulle kerrotaan raja-arvo.
    avaimet = {"YHT": lambda x: x[7] + x[8] + x[9], "K": lambda x: x[7], "L": lambda x: x[8], "T": lambda x: x[9], "KL": lambda x: x[10]}
    valitut, karjet = [], {}
    for nimi, f in avaimet.items():
        jarj = sorted((x for x in yksi if f(x) > 0), key=lambda x: (-f(x), x[5]))
        if len(jarj) > 10:
            v = f(jarj[9]); yli = [x for x in jarj if f(x) > v]; ryhma = [x for x in jarj if f(x) == v]
            jarj, raja = (yli + ryhma, None) if len(yli) + len(ryhma) <= 15 else (yli, v)
        else:
            raja = None
        idx = []
        for x in jarj:
            if not any(x is y for y in valitut):
                valitut.append(x)
            idx.append(next(i for i, y in enumerate(valitut) if y is x))
        karjet[nimi] = {"rivit": idx, "raja": raja}
    yksi = valitut
    jr = [{"jk": t["lyhenne"], "O": t["O"], "KL": t["pe_total"], "KLY": t["pe_tries_total"], "KL3": t["pe_total_b3"], "KLY3": t["pe_tries_b3"],
           "torj": t["pe_tries_b3_opponent"] - t["pe_total_b3_opponent"], "torjY": t["pe_tries_b3_opponent"],
           "juoksut": t["runs"], "paastetyt": t["runs_opponent"], "K": t["homeruns"], "Kv": t["homeruns_opponent"],
           "vapaat": t["walks"], "vapaat_v": t["walks_opponent"], "hh": t["wild_throws"], "hh_v": t["wild_throws_opponent"]}
          for t in lue(f"joukkueet_{KAUSI}_runko.json")]
    kaikki_id = {r[0] for r in runko + kausi + ura_r + yksi}
    return {"kausi": KAUSI, "paivitetty": lue(f"meta_{KAUSI}.json")["paivitetty"], "kentat": ["id", "nimi", "jk"] + K,
            "runko": runko, "kausi_kaikki": kausi, "ura": ura_r, "kaudet": kaudet, "yksi": yksi, "yksi_karjet": karjet, "joukkueet": jr,
            "linkit": sorted(haku_idt & kaikki_id),
            "kuvat": {str(p): kuvat["pelaajat"][str(p)] for p in kaikki_id if str(p) in kuvat["pelaajat"]}, "logot": kuvat["logot"]}

def vertailu_data():
    """Vertailu-sivu: joukkueet (runkosarjataulukko + tunnusluvut, keskinäiset ottelut, historia) ja pelaajat (kuten Pelaajat-sivu)."""
    k = koti_data(); pd = pelaajat_data(); tm = _tiimit()
    tn = {}
    for ph in ("runko", "jatko_ylempi", "jatko_alempi"):
        try:
            tn.update({t["lyhenne"]: t["nimi"] for t in lue(f"joukkueet_{KAUSI}_{ph}.json")})
        except FileNotFoundError:
            pass
    jo = [{x: t[x] for x in ("lyh", "O", "V", "H", "P", "juoksut", "paastetyt", "kotiutus", "torjunta", "KL%", "KLpesat")} for t in k["taulukko"]]
    ott = [[m["id"], m["pvm"][:10], m["vaihe"], tm.get(m["koti"], "?"), tm.get(m["vieras"], "?"), m["tulos"]]
           for m in sorted(lue(f"ottelut_{KAUSI}.json"), key=lambda m: m["pvm"]) if m["vaihe"] in (1, 2, 3) and m["tulos"]]
    return {"kausi": KAUSI, "joukkueet": jo, "tnimet": tn, "ottelut": ott, "jhist": k["jhist"], "logot": k["logot"],
            "pelaajat": {x: pd[x] for x in ("kentat", "vaiheet", "historia", "hkentat", "kuvat")}}

def vire_data():
    """Vire-sivu: joukkueiden ja pelaajien ottelut aikajärjestyksessä (runkosarja, pudotuspelit, karsinnat).
    Joukkue: [pvm, vaihe, vs, koti, voitto, sarjapisteet (vain runkosarja), tulos, juoksut, päästetyt, KL3, KLY3, KL3_v, KLY3_v, KL, KLY]
    Pelaaja: {id: [[ottelun indeksi joukkueen listassa, YHT, KL, KLY], ...]} vain vähintään 10 ottelua pelanneet."""
    tm = _tiimit()
    ott = {m["id"]: m for m in lue(f"ottelut_{KAUSI}.json") if m["vaihe"] in (1, 2, 3) and m["tulos"]}
    P, J = _otteluittain()
    joukkueet = collections.defaultdict(list)
    for r in sorted(J, key=lambda r: (ott.get(r["match_id"], {}).get("pvm", ""), r["match_id"])):
        m = ott.get(r["match_id"])
        if not m:
            continue
        a, b, lisa = tulos(m["tulos"]); koti = r["team_id"] == m["koti"]
        oma, vast = (a, b) if koti else (b, a); voitto = int(oma > vast)
        pw, pl = pisteet(a, b, lisa)
        joukkueet[tm.get(r["team_id"], "?")].append([m["pvm"][:10], m["vaihe"], tm.get(r["opponent_team_id"], "?"), int(koti), voitto,
            (pw if voitto else pl) if m["vaihe"] == 1 else None, f"{oma}–{vast}{lisa}", _i(r.get("runs")), _i(r.get("runs_opponent")),
            _i(r.get("pe_total_b3")), _i(r.get("pe_tries_b3")), _i(r.get("pe_total_b3_opponent")), _i(r.get("pe_tries_b3_opponent")),
            _i(r.get("pe_total")), _i(r.get("pe_tries_total")), r["match_id"]])
    indeksi = {(t, x[15]): i for t, L in joukkueet.items() for i, x in enumerate(L)}
    pel = collections.defaultdict(list); pjk = {}
    for r in P:
        t = tm.get(r["team_id"], "?"); i = indeksi.get((t, r["match_id"]))
        if i is None:
            continue
        pel[r["player_id"]].append([i, _i(r.get("homeruns")) + _i(r.get("scorings")) + _i(r.get("runs")),
                                    _i(r.get("batpe_total_succeeded")), _i(r.get("batpe_total_tries"))])
        pjk[r["player_id"]] = t
    nimet = _nimet(); kuvat = lue_kuvat()
    pel = {pid: sorted(v) for pid, v in pel.items() if len(v) >= 10}
    return {"kausi": KAUSI, "joukkueet": {t: [x[:15] + [x[15]] for x in L] for t, L in joukkueet.items()},
            "pelaajat": {str(p): {"jk": pjk[p], "o": v} for p, v in pel.items()}, "nimet": {str(p): nimet.get(p, "?") for p in pel},
            "kuvat": {str(p): kuvat["pelaajat"][str(p)] for p in pel if str(p) in kuvat["pelaajat"]}, "logot": kuvat["logot"],
            "sijat": {t["lyh"]: i + 1 for i, t in enumerate(koti_data()["taulukko"])}}

def lukkarit_data(haku_idt):
    """Lukkarit-sivu: aloittavan lukkarin ottelurivit kausilta 2023– (ks. ydin/lukkarit.py) + lukkareiden omat lyöntitilastot."""
    kaudet, kentat, nimet, pids = {}, None, {}, set()
    for k in range(KAUSI - 10, KAUSI + 1):
        try:
            d = lue(f"lukkarit_{k}.json")
        except FileNotFoundError:
            continue
        kaudet[k] = d["rivit"]; kentat = d["kentat"]; nimet.update(d["nimet"])
        pids |= {r[3] for r in d["rivit"]}
    lyonti = {}
    for k in kaudet:
        try:
            h = lue(f"historia_{k}.json")
        except FileNotFoundError:
            continue
        lyonti[k] = {laji: {pid: r for pid, r in h[laji].items() if int(pid) in pids} for laji in ("runko", "kaikki")}
    kuvat = lue_kuvat()
    return {"kausi": KAUSI, "kentat": kentat, "kaudet": kaudet, "nimet": nimet, "lyonti": lyonti, "hkentat": ["jk"] + HKENTAT,
            "linkit": sorted(haku_idt & pids), "kuvat": {str(p): kuvat["pelaajat"][str(p)] for p in pids if str(p) in kuvat["pelaajat"]},
            "logot": kuvat["logot"]}

HKENTAT = ["O", "K", "L", "T", "KL", "KLY", "KL0", "KLY0", "KL1", "KLY1", "KL2", "KLY2", "KL3", "KLY3"]

def siirtovaikutus_data():
    """Siirtovaikutus-sivu: ydin/siirtovaikutus.py:n tulos (uusin siirtovaikutus_<kausi>.json) + seuralogot."""
    import glob
    tiedostot = sorted(glob.glob(os.path.join(OUT, "siirtovaikutus_*.json")))
    if not tiedostot:
        return None
    with open(tiedostot[-1], encoding="utf-8") as f:
        sv = json.load(f)
    return {"sv": sv, "logot": lue_kuvat()["logot"]}

def ennuste_data():
    """Otteluennuste-sivu: ydin/ennuste.py:n tulos + seuralogot."""
    try:
        e = lue("ennuste.json")
    except FileNotFoundError:
        return None
    return {"e": e, "logot": lue_kuvat()["logot"]}

def talvi_data():
    """Talvisuper-sivu: ydin/talvi.py:n tulos (uusin talvi_<kausi>.json) + seuralogot (pesistulokset.fi:n logo, jos YDINin oma puuttuu)."""
    import glob
    tiedostot = sorted(glob.glob(os.path.join(OUT, "talvi_*.json")))
    if not tiedostot:
        return None
    with open(tiedostot[-1], encoding="utf-8") as f:
        d = json.load(f)
    d["logot"] = {**d.get("logot", {}), **lue_kuvat()["logot"]}
    # 3.12.2026 (Jugi): joukkueprofiilit ottelukohtaisista tilastoista (ydin/talvipohja.py), koko sarjan näkökulma
    try:
        from .talvipohja import sivun_profiilit
        d["profiilit"] = sivun_profiilit()
    except Exception as e:
        print("Talvisuper-profiilit ohitettu:", e)
    return d

def kulku_data():
    """Ottelun kulku -sivu: ydin/kulku.py:n tulos + joukkuelyhenteet ja logot."""
    try:
        d = lue(f"kulku_{KAUSI}.json")
    except FileNotFoundError:
        return None
    return {**d, "tiimit": {str(k): v for k, v in _tiimit().items()}, "logot": lue_kuvat()["logot"]}

def kopioi_kulku():
    import shutil
    p = os.path.join(OUT, f"kulku_{KAUSI}.csv")
    if os.path.exists(p):
        shutil.copy(p, os.path.join(SITE, f"kulku_{KAUSI}.csv"))

def lue_kuvat():
    try:
        return lue("kuvat.json")
    except FileNotFoundError:
        return {"pelaajat": {}, "logot": {}}

IKONIT = {
    "koti": '<path d="M3 11l9-7 9 7v9a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z"/>',
    "kausi": '<path d="M4 6h16M4 12h16M4 18h10"/>',
    "pelaajat": '<circle cx="12" cy="8" r="4"/><path d="M4 21c1-4 4-6 8-6s7 2 8 6"/>',
    "ottelut": '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',
    "joukkueet": '<path d="M12 3l7 3v6c0 4-3 7-7 9-4-2-7-5-7-9V6z"/>',
    "tulostaulut": '<path d="M8 21h8M12 17v4M7 4h10v5a5 5 0 0 1-10 0z"/><path d="M7 6H4a3 3 0 0 0 3 4M17 6h3a3 3 0 0 1-3 4"/>',
    "vire": '<path d="M3 17l5-5 4 4 8-9"/><path d="M15 7h5v5"/>',
    "talvi": '<path d="M12 2v20M4.9 6.5l14.2 11M4.9 17.5l14.2-11"/><path d="M9.5 3.5L12 6l2.5-2.5M9.5 20.5L12 18l2.5 2.5"/>',
    "kulku": '<path d="M4 19V9M10 19V5M16 19v-7M22 19H2"/>',
    "vertailu": '<path d="M7 4v16M17 4v16M3 8h8M13 16h8"/>',
    "lukkarit": '<circle cx="12" cy="6" r="3"/><path d="M12 9v6M8 21l4-6 4 6M6 12l6-2 6 2"/>',
    "siirtovaikutus": '<path d="M4 7h13l-3-3M20 17H7l3 3"/>',
    "ennuste": '<path d="M12 3v3M12 18v3M3 12h3M18 12h3"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/>',
    "sanasto": '<path d="M5 4h11a3 3 0 0 1 3 3v13H8a3 3 0 0 1-3-3z"/><path d="M5 17a3 3 0 0 1 3-3h11M10 8h5"/>',
    "sisalto": '<path d="M5 4h10l4 4v12H5z"/><path d="M9 12h6M9 16h6"/>',
    "podcast": '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3M8 21h8"/>',
}
# (avain, otsikko, tiedosto tai None = tulossa)
VALIKKO = [("koti", "Koti", "index.html"), ("kausi", "Kausi 2026", "kausi-2026.html"), ("joukkueet", "Joukkueet", "joukkueet.html"),
           ("pelaajat", "Pelaajat", "pelaajat.html"), ("ottelut", "Ottelut", "ottelut.html"), ("talvi", "Talvisuper", "talvi.html"), ("vire", "Vire", "vire.html"), ("kulku", "Ottelun kulku", "kulku.html"),
           ("lukkarit", "Lukkarit", "lukkarit.html"), ("vertailu", "Vertailu", "vertailu.html"), ("tulostaulut", "Tulostaulut", "tulostaulut.html"), ("siirtovaikutus", "Siirtovaikutus", "siirtovaikutus.html"), ("ennuste", "Otteluennuste", "ennuste.html"), None, ("sanasto", "Selitteet", "sanasto.html"), ("sisalto", "Sisältö", "sisalto.html"), ("podcast", "Podcast", "podcast.html")]

def nav(nykyinen):
    osat = []
    for v in VALIKKO:
        if v is None:
            osat.append('<span class="sep" role="separator"></span>'); continue
        avain, nimi, tied = v
        ikoni = f'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">{IKONIT[avain]}</svg>'
        if tied is None:
            osat.append(f'<a aria-disabled="true" class="off">{ikoni}{nimi}<span class="soon">tulossa</span></a>')
        else:
            cur = ' aria-current="page"' if avain == nykyinen else ""
            osat.append(f'<a href="{tied}"{cur}>{ikoni}{nimi}</a>')
    return "".join(osat)

def osat(pohja):
    with open(os.path.join(WEB, pohja), encoding="utf-8") as f:
        t = f.read()
    a, b, c = t.index("<!--TYYLI-->"), t.index("<!--SISALTO-->"), t.index("<!--SKRIPTI-->")
    return t[a + 12:b].strip(), t[b + 14:c].rstrip(), t[c + 14:].strip()

def js(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")

def rakenna(pohja, data, kohde, otsikko, valikko, haku, paivitetty):
    with open(os.path.join(WEB, "runko.html"), encoding="utf-8") as f:
        runko = f.read()
    tyyli, sisalto, skripti = osat(pohja)
    korvaa = {"__OTSIKKO__": otsikko, "__TYYLI__": tyyli, "__NAV__": nav(valikko), "__PAIVITETTY__": paivitetty, "__AVAIN__": valikko,
              "__HAKU__": js(haku), "__SISALTO__": sisalto, "__SKRIPTI__": skripti.replace("__DATA__", js(data))}
    html = runko
    for k, v in korvaa.items():
        html = html.replace(k, v, 1)
    if valikko == "sanasto":
        html = html.replace('<a class="apu"', '<a class="apu pois"', 1)
    os.makedirs(SITE, exist_ok=True)
    with open(os.path.join(SITE, kohde), "w", encoding="utf-8") as f:
        f.write(html)
    return len(html)

def kirjoita_keskukselle(k):
    """KPL Keskuksen joukkuesivun Yleiskuva lukee tämän (raw.githubusercontent.com): sama data kuin joukkueet.html."""
    taulukko = [{x: t[x] for x in t if x not in ("vire", "pistekulku")} for t in k["taulukko"]]
    d = {"kausi": k["kausi"], "paivitetty": k["paivitetty"], "taulukko": taulukko, "jhist": k["jhist"],
         "pelaajat": k["pelaajat"], "kuvat": k["kuvat"], "logot": k["logot"]}
    with open(os.path.join(OUT, "joukkueet_keskus.json"), "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, separators=(",", ":"))

def main():
    k = koti_data()
    pd = pelaajat_data()
    haku, nahty = [], set()
    for ph in ("runko", "jatko_ylempi", "jatko_alempi"):
        for r in pd["vaiheet"].get(ph, []):
            if r[0] not in nahty:
                nahty.add(r[0]); haku.append([r[0], r[1], r[2]])
    haku.sort(key=lambda h: h[1])
    import datetime
    try:
        pv = datetime.datetime.fromisoformat(k["paivitetty"]).strftime("%-d.%-m.%Y")
    except Exception:
        pv = k["paivitetty"]
    yht = dict(haku=haku, paivitetty=pv)
    kirjoita_keskukselle(k)
    print("index.html", rakenna("koti.template.html", k, "index.html", "YDIN 2027 Koti", "koti", **yht))
    print("kausi-2026.html", rakenna("kausi2026.template.html", k, "kausi-2026.html", "YDIN 2027 Kausi 2026", "kausi", **yht))
    print("joukkueet.html", rakenna("joukkueet.template.html", k, "joukkueet.html", "YDIN 2027 Joukkueet", "joukkueet", **yht))
    kopioi_lyonnit()
    print("pelaajat.html", rakenna("pelaajat.template.html", pd, "pelaajat.html", "YDIN 2027 Pelaajat", "pelaajat", **yht))
    print("ottelut.html", rakenna("ottelut.template.html", ottelut_data(), "ottelut.html", "YDIN 2027 Ottelut", "ottelut", **yht))
    print("tulostaulut.html", rakenna("tulostaulut.template.html", tulostaulut_data({h[0] for h in haku}), "tulostaulut.html", "YDIN 2027 Tulostaulut", "tulostaulut", **yht))
    tv = talvi_data()
    if tv:
        print("talvi.html", rakenna("talvi.template.html", tv, "talvi.html", "YDIN 2027 Talvisuper", "talvi", **yht))
    kl = kulku_data()
    if kl:
        kopioi_kulku()
        print("kulku.html", rakenna("kulku.template.html", kl, "kulku.html", "YDIN 2027 Ottelun kulku", "kulku", **yht))
    print("vire.html", rakenna("vire.template.html", vire_data(), "vire.html", "YDIN 2027 Vire", "vire", **yht))
    print("vertailu.html", rakenna("vertailu.template.html", vertailu_data(), "vertailu.html", "YDIN 2027 Vertailu", "vertailu", **yht))
    print("lukkarit.html", rakenna("lukkarit.template.html", lukkarit_data({h[0] for h in haku}), "lukkarit.html", "YDIN 2027 Lukkarit", "lukkarit", **yht))
    sv = siirtovaikutus_data()
    if sv:
        print("siirtovaikutus.html", rakenna("siirtovaikutus.template.html", sv, "siirtovaikutus.html", "YDIN 2027 Siirtovaikutus", "siirtovaikutus", **yht))
    en = ennuste_data()
    if en:
        print("ennuste.html", rakenna("ennuste.template.html", en, "ennuste.html", "YDIN 2027 Otteluennuste", "ennuste", **yht))
    # Sisältö: suljettu työtila (valikossa 20.11.2026 Jugin toiveesta). Sivu on julkinen kuori; sisältö YDIN Sisältö -tietokannasta vain
    # kirjautuneille sallituille (RLS). Julkaistava avain on tarkoitettu selaimeen – sillä ei pääse dataan ilman oikeutta.
    print("sisalto.html", rakenna("sisalto.template.html", {"url": "https://oflffauxlpwrufkijxvl.supabase.co",
          "avain": "sb_publishable_92je7YGANpmvcFTJrL54Gg_wEFJ7Rzb"}, "sisalto.html", "YDIN 2027 Sisältö", "sisalto", **yht))
    # Podcast (21.11.2026): viikon nostot + vinkkilaatikko podcastin tekijöille. Valikossa Jugin pyynnöstä 21.11.2026,
    # sama YDIN Sisältö -tietokanta, oikeus osiokohtaisesti (sallitut.osiot sisältää 'podcast').
    print("podcast.html", rakenna("podcast.template.html", {"url": "https://oflffauxlpwrufkijxvl.supabase.co",
          "avain": "sb_publishable_92je7YGANpmvcFTJrL54Gg_wEFJ7Rzb"}, "podcast.html", "YDIN 2027 Podcast", "podcast", **yht))
    print("sanasto.html", rakenna("sanasto.template.html", {}, "sanasto.html", "YDIN 2027 Selitteet", "sanasto", **yht))
    print([(t["lyh"], t["P"]) for t in k["taulukko"]])

if __name__ == "__main__":
    main()
