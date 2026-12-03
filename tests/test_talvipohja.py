from ydin.ennuste import KENTAT
from ydin.talvipohja import kpl_rivit


def _rivi(match, team, opp, koti, won, tries=10, **kw):
    x = {k: 0 for k in KENTAT}
    x.update(match_id=match, team_id=team, opponent_team_id=opp, is_home=koti, won=won, series_phase_id=14, pe_tries_total=tries, **kw)
    return [x[k] for k in KENTAT]


def test_kpl_rivit_vain_kpl_ja_pelatut():
    d = {"kausi": 2026, "kentat": KENTAT, "tiimit": {"1": [1, "KPL", "Kouvolan Pallonlyöjät"], "2": [2, "IPV", "Imatran Pallo-Veikot"]},
         "ottelut": [{"id": 10, "pvm": "2026-01-09T22:30:00.000000Z", "tulos": "2-0", "peruttu": False},
                     {"id": 11, "pvm": "2026-01-17T13:00:00.000000Z", "tulos": None, "peruttu": False},
                     {"id": 12, "pvm": "2026-01-20T13:00:00.000000Z", "tulos": "0-2", "peruttu": False}],
         "rivit": [_rivi(10, 1, 2, 1, 1, runs=5), _rivi(10, 2, 1, 0, 0), _rivi(11, 1, 2, 0, 0), _rivi(12, 1, 2, 1, 0, tries=0)]}
    r = kpl_rivit(d, "talvisuper")
    assert [x["id"] for x in r] == [10]            # pelaamaton (11) ja tilastoimaton (12) pois, vain KPL:n rivi
    assert r[0]["vastustaja"] == "IPV" and r[0]["kotona"] and r[0]["voitto"]
    assert r[0]["pvm"] == "2026-01-10"             # Helsingin aika (22.30Z = seuraava päivä)
    assert r[0]["data"]["runs"] == 5 and r[0]["sarja"] == "talvisuper"


def test_profiili_prosentit_summista():
    from ydin.talvipohja import _profiili
    a = {k: 0 for k in KENTAT}; b = dict(a)
    a.update(pe_total_b0=3, pe_tries_b0=4, pe_total_b0_opponent=1, pe_tries_b0_opponent=5, runs=4, pe_tries_b3=2)
    b.update(pe_total_b0=1, pe_tries_b0=6, pe_total_b3=2, pe_tries_b3=3, runs=2)
    p = _profiili([a, b])
    assert p["O"] == 2 and p["KL0"] == [4, 10] and p["KL"] == [6, 13] and p["vKL0"] == [1, 5]
    assert p["runs"] == 6 and p["pe_tries_b3"] == 5
