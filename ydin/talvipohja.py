"""Miesten Talvisuper: ottelukohtaiset joukkuetilastot → data/talvipohja/<kausi>.json.gz (sama muoto kuin
data/ottelupohja) sekä KPL:n ottelut KPL Keskukseen → data/out/kpl_ottelut.json.

Jugi 3.12.2026: Talvisuper analysoidaan samoilla tilastoilla ja mittareilla kuin Superpesis, mutta omana
sarjanaan (eri seasonSeries-tunnus, ks. kaudet.TALVI). YDIN katsoo koko sarjaa, Keskus KPL:n näkökulmaa.
Huom: stats-tool palauttaa Talvisuperin rivit vain ilman level-rajausta (level=1 = Superpesis).
Päättyneet kaudet haetaan vain kerran (välimuisti), kuluva joka ajolla: 2 hakua (otteluluettelo + joukkuerivit).

Ajo: python -m ydin.talvipohja [--kausi 2027]"""
import argparse, datetime, gzip, json, os
from zoneinfo import ZoneInfo
from . import haku, kaudet, pisteytys
from .ennuste import KENTAT, lue_kausi as lue_superpesis

JUURI = os.path.join(os.path.dirname(__file__), "..")
POHJA = os.path.join(JUURI, "data", "talvipohja")
OUT = os.path.join(JUURI, "data", "out")
KPL = "KPL"
HKI = ZoneInfo("Europe/Helsinki")


def _polku(kausi):
    return os.path.join(POHJA, f"{kausi}.json.gz")


def lue_kausi(kausi):
    with gzip.open(_polku(kausi), "rt", encoding="utf-8") as f:
        return json.load(f)


def hae_kausi(kausi):
    ss = kaudet.TALVI[kausi]
    ott, maps = haku.ottelut(ss)
    tiimit = {}
    for t in maps.get("team", []):
        v = t["value"]; tiimit[t["id"]] = [v.get("sport_club_id") or t["id"], v.get("shorthand"), v.get("name")]
    vaiheet = {p["id"]: p["value"]["name"] for p in maps.get("phase", [])}
    rivit = haku._get(f"{haku.API_V1}/stats-tool/teams?seasonSeries={ss}&limit=20000").get("data", [])
    d = {"kausi": kausi, "sarja": "talvisuper", "seasonSeries": ss, "tiimit": {str(k): v for k, v in tiimit.items()},
         "vaiheet": {str(k): v for k, v in vaiheet.items()},
         "ottelut": [{"id": o["id"], "pvm": o["date"], "koti": o["home"], "vieras": o["away"], "vaihe": o["series"]["phase"],
                      "tulos": (o.get("result") or {}).get("result_string"), "stadion": (o.get("stadium") or {}).get("name"),
                      "peruttu": bool(o.get("canceled") or o.get("invalidated"))} for o in ott],
         "rivit": [[r.get(k) or 0 for k in KENTAT] for r in rivit], "kentat": KENTAT}
    os.makedirs(POHJA, exist_ok=True)
    with gzip.open(_polku(kausi), "wt", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, separators=(",", ":"))
    return d


def paivita(kuluva=None):
    """Päättyneet Talvisuper-kaudet vain jos puuttuvat, kuluva aina."""
    kuluva = kuluva or max(kaudet.TALVI)
    for k in sorted(kaudet.TALVI):
        if k == kuluva or not os.path.exists(_polku(k)):
            d = hae_kausi(k)
            print(f"Talvisuper {k}: {len(d['ottelut'])} ottelua, {len(d['rivit'])} joukkueriviä")


# ---------- joukkueprofiilit (YDIN Talvisuper-sivu, koko sarja) ----------
PROSENTIT = {"KL": ("pe_total", "pe_tries"), "KL0": ("pe_total_b0", "pe_tries_b0"), "KL1": ("pe_total_b1", "pe_tries_b1"),
             "KL2": ("pe_total_b2", "pe_tries_b2"), "KL3": ("pe_total_b3", "pe_tries_b3")}


def _summa(rivit, k, s=""):
    if k in ("pe_total", "pe_tries"):
        return sum(r[f"{k}_b{n}{s}"] for r in rivit for n in range(4))
    return sum(r[k + s] for r in rivit)


def _profiili(rivit):
    """Yhden joukkueen (tai koko sarjan) tunnusluvut otteluriveistä. Prosentit = onnistuneet / yritykset yhteensä."""
    o = len(rivit)
    out = {"O": o}
    for nimi, (onn, yrit) in PROSENTIT.items():
        a, b = _summa(rivit, onn), _summa(rivit, yrit)
        out[nimi] = [a, b]                                   # oma sisäpeli
        va, vb = _summa(rivit, onn, "_opponent"), _summa(rivit, yrit, "_opponent")
        out["v" + nimi] = [va, vb]                           # vastustajan sisäpeli = oma ulkopeli
    for k in ("runs", "runs_opponent", "homeruns", "homeruns_opponent", "pe_tries_b3"):
        out[k] = _summa(rivit, k)
    return out


def profiilit(kausi):
    """{kausi, joukkueet: {lyh: profiili}, sarja: profiili, otteluita} pelatuista, tilastoiduista otteluista."""
    d = lue_kausi(kausi)
    K = d["kentat"]; ott = {o["id"]: o for o in d["ottelut"]}
    lyh = lambda i: (d["tiimit"].get(str(i)) or [None, "?"])[1]
    per = {}
    for r in d["rivit"]:
        x = dict(zip(K, r)); o = ott.get(x["match_id"])
        if not o or o["peruttu"] or not o["tulos"] or not x.get("pe_tries_total"):
            continue
        per.setdefault(lyh(x["team_id"]), []).append(x)
    kaikki = [x for v in per.values() for x in v]
    return {"kausi": kausi, "otteluita": len(kaikki) // 2, "joukkueet": {t: _profiili(v) for t, v in sorted(per.items())},
            "sarja": _profiili(kaikki) if kaikki else None}


def sivun_profiilit():
    """Talvisuper-sivulle: kuluvan talven profiilit, ja vertailutasoksi edellisen talven profiilit.
    Ennen kuin kuluvalla talvella on pelattu, sivu näyttää edellisen talven (merkitään selvästi)."""
    kaudet_ = [k for k in sorted(kaudet.TALVI) if os.path.exists(_polku(k))]
    if not kaudet_:
        return None
    nyt = profiilit(kaudet_[-1])
    edel = profiilit(kaudet_[-2]) if len(kaudet_) > 1 else None
    return {"nyt": nyt, "edellinen": edel}


def _pvm(s):
    return datetime.datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(HKI).date().isoformat()


def kpl_rivit(d, sarja):
    """KPL:n pelatut ottelut Keskuksen kpl_ottelut-tauluun: {id, sarja, kausi, vaihe, pvm, vastustaja, kotona, voitto, tulos, data}."""
    K = d["kentat"]; ott = {o["id"]: o for o in d["ottelut"]}
    lyh = lambda i: (d["tiimit"].get(str(i)) or [None, "?"])[1]
    out = []
    for r in d["rivit"]:
        x = dict(zip(K, r)); o = ott.get(x["match_id"])
        if lyh(x["team_id"]) != KPL or not o or o["peruttu"] or not o["tulos"]:
            continue
        data = {k: x[k] for k in K[6:]}
        if not (data.get("pe_tries_total") or 0):   # tilastoimaton ottelu (ei kärkilyöntejä) jätetään pois
            continue
        out.append({"id": x["match_id"], "sarja": sarja, "kausi": d["kausi"], "vaihe": x["series_phase_id"], "pvm": _pvm(o["pvm"]),
                    "vastustaja": lyh(x["opponent_team_id"]), "kotona": bool(x["is_home"]), "voitto": bool(x["won"]), "tulos": o["tulos"], "data": data, "_tiimi": x["team_id"]})
    return sorted(out, key=lambda r: (r["pvm"], r["id"]))


def lisaa_pisteytys(rivit):
    """3. lyönnin pisteytys (ks. pisteytys.py) rivien dataan. Jos tapahtumia ei ole, kentät jäävät pois."""
    talvi = pisteytys.talvisuper([(r["id"], r["_tiimi"]) for r in rivit if r["sarja"] == "talvisuper"])
    for r in rivit:
        tiimi = r.pop("_tiimi")
        p = talvi.get(r["id"]) if r["sarja"] == "talvisuper" else pisteytys.superpesis(r["kausi"], r["id"], tiimi)
        r["data"].update(p or {})


def vie_keskukseen():
    """data/out/kpl_ottelut.json: KPL:n uusimman Superpesis-kauden ja kaikkien Talvisuper-kausien ottelut.
    KPL Keskus hakee tiedoston julkisesta reposta (edge function kpl-ottelut) ja päivittää taulun kpl_ottelut."""
    rivit = []
    sp = max(kaudet.MSU)
    try:
        rivit += kpl_rivit(lue_superpesis(sp), "superpesis")
    except FileNotFoundError:
        print(f"Superpesis {sp}: ottelupohja puuttuu")
    for k in sorted(kaudet.TALVI):
        if os.path.exists(_polku(k)):
            rivit += kpl_rivit(lue_kausi(k), "talvisuper")
    lisaa_pisteytys(rivit)
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "kpl_ottelut.json"), "w", encoding="utf-8") as f:
        json.dump({"paivitetty": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"), "ottelut": rivit}, f, ensure_ascii=False, indent=0)
    print("kpl_ottelut.json:", {s: sum(1 for r in rivit if r["sarja"] == s) for s in ("superpesis", "talvisuper")})
    return rivit


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kausi", type=int)
    a = ap.parse_args()
    paivita(a.kausi)
    vie_keskukseen()


if __name__ == "__main__":
    main()
