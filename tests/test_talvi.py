from ydin.talvi import muodosta

def _m(i, h, a, tulos=None, ryhma=1):
    r = None
    if tulos:
        r = {"result_string": tulos, "runs_home_first_period": 5, "runs_away_first_period": 2,
             "runs_home_second_period": 3, "runs_away_second_period": 3}
    return {"id": i, "home": h, "away": a, "date": f"2027-01-0{i}T15:00:00.000000Z", "result": r,
            "series": {"group": ryhma, "phase": 14}, "stadium": {"name": "Halli"}}

def test_taulukko_ja_ohjelma():
    maps = {"team": [{"id": 1, "value": {"shorthand": "KPL"}}, {"id": 2, "value": {"shorthand": "IPV"}},
                     {"id": 3, "value": {"shorthand": "ViVe"}}],
            "group": [{"id": 1, "value": {"name": "Lohko B"}}], "phase": [{"id": 14, "value": {"name": "Alkulohkot"}}]}
    d = muodosta([_m(1, 2, 1, "0-2 (2-5, 3-3)"), _m(2, 1, 3)], maps, 2027, 3745)
    assert [o["koti"] for o in d["ottelut"]] == ["IPV", "KPL"]
    t = {r["jk"]: r for r in d["taulukot"]["Lohko B"]}
    assert t["KPL"]["V"] == 1 and t["IPV"]["H"] == 1 and t["ViVe"]["O"] == 0
    assert d["taulukot"]["Lohko B"][0]["jk"] == "KPL"


def test_pudotuspelin_avoimet_paikat():
    """19.12.2026: finaaliviikonlopun paikat (joukkue sanakirjana) kaatoivat koko Talvisuper-haun."""
    maps = {"team": [{"id": 1, "value": {"shorthand": "KPL"}}, {"id": 2, "value": {"shorthand": "IPV"}}],
            "group": [{"id": 1, "value": {"name": "Lohko B"}}, {"id": 9, "value": {"name": "Finaaliviikonloppu – Oulu"}}],
            "phase": [{"id": 14, "value": {"name": "Alkulohkot"}}]}
    paikka = lambda i, n: {"id": i, "name": n, "shorthand": n, "temp": True}
    d = muodosta([_m(1, 2, 1, "0-2 (2-5, 3-3)"), _m(2, paikka(9774, "PO1"), paikka(9775, "PO2"), ryhma=9), _m(3, 1, paikka(9779, "VE"), ryhma=9)], maps, 2027, 3745)
    assert [(o["koti"], o["vieras"], o["avoimet"]) for o in d["ottelut"]] == [("IPV", "KPL", []), ("Pronssiottelu 1", "Pronssiottelu 2", ["Pronssiottelu 1", "Pronssiottelu 2"]), ("KPL", "Välierä", ["Välierä"])]
    assert {r["jk"] for r in d["taulukot"]["Lohko B"]} == {"KPL", "IPV"}
