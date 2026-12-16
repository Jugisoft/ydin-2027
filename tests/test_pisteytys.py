import json
from ydin.pisteytys import ottelun_pisteet, talvisuper

KPL, VAST = 1, 2


def _s(pl, *t):
    return {"texts": [{"type": "player", "id": pl}, *t]}


ETENI, PALO = {"type": "stat", "pointhits": 1}, {"type": "stat", "out": 1}
KARKI_EI = {"type": "stat", "pointhitf": 1}


def _g(team, *tapahtumat, r=(9, 5, None, None, None), n=3, tyyppi=None, period=0):
    eka = {"texts": [{"type": "hit"}] + ([{"type": tyyppi}] if tyyppi else []), "runnersAtBases": list(r)}
    return {"period": period, "team": team, "inning": 0, "hitNumber": n, "hit": {"x": "50", "y": "50"}, "events": [eka, *tapahtumat]}


def _p(*g):
    return {k: v for k, v in ottelun_pisteet({"events": list(g)}, KPL).items() if v}


def test_ulkopeli():
    assert _p(_g(VAST, tyyppi="hit-caught")) == {"p3_ulko_2": 1}                          # koppi
    assert _p(_g(VAST, _s(9, PALO), tyyppi="hit-out")) == {"p3_ulko_2": 1}               # laiton: lyöjä palaa, keula jää ykköselle
    assert _p(_g(VAST, _s(5, PALO, KARKI_EI))) == {"p3_ulko_2": 1}                       # keulapalo
    assert _p(_g(VAST, _s(5, ETENI), _s(9, PALO))) == {"p3_ulko_1": 1}                   # takapalo
    assert _p(_g(VAST, _s(5, ETENI), _s(9))) == {"p3_ulko_0": 1}


def test_sisapeli_ja_rajaukset():
    assert _p(_g(KPL, _s(5, ETENI))) == {"p3_sisa_2": 1}
    assert _p(_g(KPL, _s(6, ETENI), _s(5, PALO), r=(9, 5, 6, None, None))) == {"p3_sisa_1": 1}
    assert _p(_g(KPL, tyyppi="hit-caught", r=(9, None, 6, None, None))) == {"p3_sisa_0": 1}
    # ei mukana: 2. lyönti, kolmosella etenijä, 0-tilanne, supervuoro, vastustajan 2-tilanne
    assert _p(_g(KPL, _s(5, ETENI), n=2), _g(KPL, r=(9, 5, None, 7, None)), _g(KPL, r=(9, None, None, None, None)),
              _g(KPL, _s(5, ETENI), period=2), _g(VAST, r=(9, None, 6, None, None))) == {}


def test_talvisuper_haetaan_kerran(tmp_path):
    haut = []
    def hae(m):
        haut.append(m)
        if m == 12: raise RuntimeError("verkko")
        return {"finished": m != 11, "events": [_g(KPL, _s(5, ETENI))]}
    p = str(tmp_path / "m.json")
    r = talvisuper([(10, KPL), (11, KPL), (12, KPL)], hae, p)
    assert r[10]["p3_sisa_2"] == 1 and 11 not in r and 12 not in r
    talvisuper([(10, KPL)], hae, p)
    assert haut == [10, 11, 12] and list(json.load(open(p))) == ["10"]
