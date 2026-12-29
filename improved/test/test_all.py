"""Tests of the chain on made-up files. python3 test/test_all.py <made-up inputs folder> [<out folder>]

Writes each check with its pair of numbers. Printed values of the paper appear only in check_printed_arithmetic, as a
check of the one step that runs on printed values (note 8 and note 31), never in code/.
"""
import json, os, sys, tempfile
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "code"))
sys.path.insert(0, HERE)
import chain  # noqa: E402
import run_all  # noqa: E402
import independent as ind  # noqa: E402


def close(a, b, tol=1e-6):
    return abs(a - b) <= tol * max(1.0, abs(b))


def run_tests(inp, overrides=None):
    cfg = json.load(open(os.path.join(HERE, "..", "code", "settings.json")))
    cfg.update(overrides or {})
    cfg_path = os.path.join(tempfile.mkdtemp(), "settings.json")
    json.dump(cfg, open(cfg_path, "w"))
    res = []
    chk = lambda name, ours, target, ok: res.append((name, ours, target, bool(ok)))

    # 1. Employment from hand-made records: employed only, monthly mean, two-step crosswalk with equal splits,
    #    tradable share from the industry map.
    rec = pd.DataFrame({"HRYEAR4": ["2012", "2012", "2012", "2012", "2022"], "HRMONTH": ["1", "2", "1", "1", "1"],
                        "PEMLR": ["1", "2", "4", "1", "1"], "PTIO1OCD": ["100", "100", "100", "100", "900"],
                        "PEIOIND": ["1070", "0770", "1070", "4670", "1070"], "PWCMPWGT": ["10", "30", "99", "20", "40"]})
    cws = {"2012": [pd.DataFrame({"a": ["100", "100"], "b": ["S1", "S2"]}), pd.DataFrame({"a": ["S1", "S2", "S2"], "b": ["2411", "2421", "3311"]})],
           "2022": [pd.DataFrame({"a": ["900"], "b": ["S9"]}), pd.DataFrame({"a": ["S9"], "b": ["S1"]}), pd.DataFrame({"a": ["S1"], "b": ["2411"]})]}
    imap = pd.DataFrame({"ind": ["1070", "0770", "4670"], "sec": ["C", "F", "G"]})
    e = chain.employment_from_records(rec, cfg["employment_sources"]["cps"], cws, imap, cfg)
    got = {(r.isco2, r.year): (round(r.employment, 9), round(r.tradable_emp, 9)) for r in e.itertuples()}
    # month 1: rows 1 (C, 10) and 4 (G, 20); month 2: row 2 (F, 30). Mean over the two months.
    want = {(24, 2012): (((10 + 20) * 0.75 + 30 * 0.75) / 2, (10 * 0.75) / 2), (33, 2012): (((10 + 20) * 0.25 + 30 * 0.25) / 2, (10 * 0.25) / 2),
            (24, 2022): (40.0, 40.0)}
    chk("employment and tradable employment, hand-made records", got, want,
        set(got) == set(want) and all(close(got[k][0], v[0]) and close(got[k][1], v[1]) for k, v in want.items()))

    # 2. Controls: FTE-weighted mean within two digits, through the crosswalks.
    us = pd.DataFrame({"census2010": ["100", "200"], "software": ["10", "40"], "robot": ["1", "1"], "offshor": ["0", "3"], "fte": ["1", "3"]})
    ct = chain.controls_by_isco2(us, [pd.DataFrame({"a": ["100", "200"], "b": ["S1", "S2"]}), pd.DataFrame({"a": ["S1", "S2"], "b": ["2411", "2412"]})], cfg)
    chk("controls, FTE-weighted mean (10*1+40*3)/4", float(ct["software"].iloc[0]), 32.5, close(ct["software"].iloc[0], 32.5))

    # 1b. (Second check) A cell with no record in one of two periods: its annual mean counts the empty period as zero.
    rec2 = rec.assign(PTIO1OCD=["100", "200", "100", "100", "900"])
    cws2 = {"2012": [pd.DataFrame({"a": ["100", "200"], "b": ["S1", "S3"]}), pd.DataFrame({"a": ["S1", "S3"], "b": ["2411", "3311"]})],
            "2022": cws["2022"]}
    e2 = chain.employment_from_records(rec2, cfg["employment_sources"]["cps"], cws2, imap, cfg)
    g2 = {(r.isco2, r.year): round(r.employment, 9) for r in e2.itertuples()}
    w2 = {(24, 2012): (10 + 20) / 2, (33, 2012): 30 / 2, (24, 2022): 40.0}
    chk("employment, a cell absent in one of two months counts it as zero", g2, w2,
        set(g2) == set(w2) and all(close(g2[k], v) for k, v in w2.items()))

    # 2a. (Second check) Controls through uneven crosswalk links that cross two-digit groups: the split must weigh.
    #     100 (fte 1, software 10) -> S1, S2; 200 (fte 3, software 40) -> S2. S1 -> 2411; S2 -> 2412, 3311.
    #     Group 24: 100 weighs 0.5 + 0.25, 200 weighs 3 * 0.5: (10*0.75 + 40*1.5) / 2.25 = 30.
    #     Group 33: 100 weighs 0.25, 200 weighs 1.5: (10*0.25 + 40*1.5) / 1.75.
    us2 = pd.DataFrame({"census2010": ["100", "200"], "software": ["10", "40"], "robot": ["1", "1"], "offshor": ["0", "3"], "fte": ["1", "3"]})
    ct2 = chain.controls_by_isco2(us2, [pd.DataFrame({"a": ["100", "100", "200"], "b": ["S1", "S2", "S2"]}),
                                        pd.DataFrame({"a": ["S1", "S2", "S2"], "b": ["2411", "2412", "3311"]})], cfg).set_index("isco2")
    got2 = (float(ct2.loc[24, "software"]), float(ct2.loc[33, "software"]))
    want2 = (30.0, (10 * 0.25 + 40 * 1.5) / 1.75)
    chk("controls through uneven crosswalk links (groups 24, 33)", got2, want2, close(got2[0], want2[0]) and close(got2[1], want2[1]))

    # 2b. The free Eurostat stand-in (off by default): only sex T, the chosen age band and two-digit codes are kept.
    es = pd.DataFrame({"freq": "A", "isco08": ["OC24", "OC24", "OC24", "OC2", "OC24"], "age": ["Y_GE15", "Y15-64", "Y_GE15", "Y_GE15", "Y_GE15"],
                       "sex": ["T", "T", "M", "T", "T"], "unit": "THS_PER", "geo": ["AT", "AT", "AT", "AT", "EL"],
                       "TIME_PERIOD": ["2012"] * 5, "OBS_VALUE": ["104.3", "100.9", "60", "500", "7"]})
    ee = chain.employment_from_eurostat(es, cfg)[["country", "isco2", "year", "employment"]].values.tolist()
    chk("Eurostat stand-in rows kept", ee, [["AUT", 24, 2012, 104.3], ["GRC", 24, 2012, 7.0]],
        ee == [["AUT", 24, 2012, 104.3], ["GRC", 24, 2012, 7.0]])

    # 3. Regression against statsmodels (OLS, controls, one-digit and country dummies, HC1).
    import statsmodels.formula.api as smf
    rng = np.random.default_rng(3)
    s = pd.DataFrame({"country": rng.choice(list("ABCDE"), 300), "isco1": rng.integers(1, 10, 300), "exposure": rng.random(300),
                      "trade": rng.random(300), "software": rng.random(300), "robot": rng.random(300), "offshor": rng.random(300)})
    s["growth_pct"] = 3 + 40 * s["exposure"] + 5 * s["trade"] + rng.normal(0, 10, 300)
    r = chain.regress(s, "growth_pct", ["trade", "software", "robot", "offshor"], True, cfg)
    m = smf.ols("growth_pct ~ exposure + trade + software + robot + offshor + C(isco1) + C(country)", data=s).fit(cov_type="HC1")
    chk("coefficient vs statsmodels", r["coef"], float(m.params["exposure"]), close(r["coef"], m.params["exposure"]))
    chk("HC1 s.e. vs statsmodels", r["se"], float(m.bse["exposure"]), close(r["se"], m.bse["exposure"]))

    # 4. End to end on the made-up files, against the separate implementation.
    out = tempfile.mkdtemp()
    t, cells = run_all.main(inp, out, cfg_path)
    sep = ind.cells(inp)
    chk("sample cells vs separate code (786 planted)", len(cells), len(sep), len(cells) == len(sep) == 786)
    mg = cells.merge(sep, on=["country", "isco2"], suffixes=("", "_s"))
    for v in ("exposure", "growth_pct", "trade", "software", "robot", "offshor"):
        gap = float((mg[v] - mg[v + "_s"]).abs().max()) if len(mg) else np.inf
        chk(f"{v}, max gap to separate code", gap, 0.0, gap < 1e-6 and len(mg) == len(sep))
    occ = sorted(cells["isco2"].unique())
    chk("occupations: 36, none excluded", len(occ), 36, len(occ) == 36 and not set(occ) & set(cfg["excluded_isco2"]))
    chk("countries: 22", cells["country"].nunique(), 22, cells["country"].nunique() == 22)
    for col, y in (("col2", "growth_pct"), ("col1", "growth_log")):
        for w, wc in (("with", True), ("without", False)):
            b, se, n = ind.ols(sep, y, wc)
            k = f"{col}_{w}"
            chk(f"{k} coefficient vs separate code", t[k]["coef"], b, close(t[k]["coef"], b))
            chk(f"{k} s.e. vs separate code", t[k]["se"], se, close(t[k]["se"], se))
    sd = float(sep["exposure"].std())
    chk("s.d. of exposure and headline vs separate code", t["headline"], sd * ind.ols(sep, "growth_pct", True)[0],
        close(t["headline"], sd * ind.ols(sep, "growth_pct", True)[0]))
    planted = pd.read_csv(os.path.join(inp, "planted_cells.csv"))
    mp = cells.merge(planted[["country", "isco2", "growth_pct"]], on=["country", "isco2"], suffixes=("", "_p"))
    gp = float((mp["growth_pct"] - mp["growth_pct_p"]).abs().max()) if len(mp) == len(planted) else np.inf
    chk("growth vs planted growth (made-up weights rounded to 4 decimals)", gp, 0.0, gp < 1e-4)
    chk("(diagnostic) column 2 slope near the planted 50 (noise only)", round(t["col2_with"]["coef"], 3), 50.0,
        abs(t["col2_with"]["coef"] - 50) < 4 * t["col2_with"]["se"])
    return res


def check_printed_arithmetic():
    """Notes 8 and 31 of the paper: the conversion step on printed values only."""
    return [("note 8: 0.176 * 64.09928, one decimal", round(0.176 * 64.09928, 1), 11.3, round(0.176 * 64.09928, 1) == 11.3),
            ("note 31: 0.176 * -4.76429, two decimals", round(0.176 * -4.76429, 2), -0.84, round(0.176 * -4.76429, 2) == -0.84)]


def main(inp, out_dir):
    res = run_tests(inp) + check_printed_arithmetic()
    lines = [f"{'PASS' if ok else 'FAIL'}  {name}: ours {ours} / target {target}" for name, ours, target, ok in res]
    os.makedirs(out_dir, exist_ok=True)
    open(os.path.join(out_dir, "checks.txt"), "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))
    print(f"{sum(r[3] for r in res)} of {len(res)} passed")
    return all(r[3] for r in res)


if __name__ == "__main__":
    sys.exit(0 if main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "out") else 1)
