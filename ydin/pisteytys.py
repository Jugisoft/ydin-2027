"""KPL:n 3. lyönnin pisteytys ottelutapahtumista → kpl_ottelut.json:n data-kentät (Juuso Ilanderin malli, Jugi 16.12.2026).

Ulkopeli (kentät p3_ulko_2/1/0): vastustajan 3. lyönti 1-tilanteessa (etenijä vain ykkösellä).
  2 p = keula (kärkietenijä) ei pääse kakkoselle (koppi, keulapalo, laiton tai jää ykköselle)
  1 p = keula pääsee, mutta tulee takapalo · 0 p = keula pääsee eikä tule paloa
Sisäpeli (kentät p3_sisa_2/1/0): KPL:n oma 3. lyönti vaihtotilanteessa (etenijä ykkösellä, kakkosella tai molemmilla, kolmonen tyhjä).
  2 p = keula pääsee eteenpäin, ei paloa · 1 p = keula pääsee, mutta tulee takapalo · 0 p = keula ei pääse
Kentissä on tilanteiden määrät pisteittäin. Vain jaksot 1–2 (kuten lyonnit.py).

Superpesis luetaan jo haetuista tapahtumista. Talvisuperista haetaan vain KPL:n ottelut, kerran per päättynyt ottelu,
ja talteen jää vain pistemäärät (data/talvipohja/kpl_pisteytys.json), ei lyöntidataa."""
import json, os
from . import haku, tapahtumat
from .lyonnit import osat, tila

VALIMUISTI = os.path.join(os.path.dirname(__file__), "..", "data", "talvipohja", "kpl_pisteytys.json")
KENTAT = [f"p3_{o}_{p}" for o in ("ulko", "sisa") for p in (2, 1, 0)]


def _keula_ja_takapalo(g, keula):
    """(pääsikö keula eteenpäin, paloiko joku muu kuin keula)"""
    _, _, st = osat(g)
    taka = False
    for e in g.get("events") or []:
        tx = [t for t in e.get("texts") or [] if isinstance(t, dict)]
        pl = next((t.get("id") for t in tx if t.get("type") == "player"), None)
        if pl is not None and pl != keula and any(t.get("type") == "stat" and "out" in t for t in tx):
            taka = True
    return ("pointhits" in st or "homerun" in st), taka


def ottelun_pisteet(d, joukkue):
    """{p3_ulko_2: n, …} joukkueen (KPL) näkökulmasta."""
    out = dict.fromkeys(KENTAT, 0)
    for g in d.get("events") or []:
        if g.get("period") not in (0, 1) or g.get("team") is None or g.get("hitNumber") != 3 or not g.get("hit"):
            continue
        r = ((g.get("events") or [{}])[0].get("runnersAtBases")) or []
        t = tila(r)
        oma = g["team"] == joukkue
        if t not in (("1", "2", "1–2") if oma else ("1",)):
            continue
        paasi, taka = _keula_ja_takapalo(g, r[1] if t == "1" else r[2])
        if oma: p = (1 if taka else 2) if paasi else 0
        else: p = (1 if taka else 0) if paasi else 2
        out[f"p3_{'sisa' if oma else 'ulko'}_{p}"] += 1
    return out


def superpesis(kausi, ottelu, joukkue):
    if not os.path.exists(tapahtumat.polku(kausi, ottelu)):
        return None
    return ottelun_pisteet(tapahtumat.lue(kausi, ottelu), joukkue)


def talvisuper(ottelut, hae=haku.tapahtumat, polku=VALIMUISTI):
    """ottelut = [(ottelu_id, joukkue_id)] → {ottelu_id: pisteet}. Haettua ei haeta uudelleen; virhe yhdessä ei estä muita."""
    muisti = json.load(open(polku, encoding="utf-8")) if os.path.exists(polku) else {}
    for mid, tiimi in ottelut:
        if str(mid) in muisti: continue
        try:
            d = hae(mid)
        except Exception as e:                        # yritetään uudelleen seuraavalla ajolla
            print(f"Pisteytys {mid}: haku epäonnistui ({e})"); continue
        if d.get("finished"): muisti[str(mid)] = ottelun_pisteet(d, tiimi)
    with open(polku, "w", encoding="utf-8") as f:
        json.dump(muisti, f, ensure_ascii=False, indent=0, sort_keys=True)
    return {int(k): v for k, v in muisti.items()}
