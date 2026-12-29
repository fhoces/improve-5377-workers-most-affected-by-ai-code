"""A second, separate implementation of the cells of Table A B.1, written from log/frozen.txt with the frozen choices
fixed here (dictionaries and matrix algebra instead of the chain's merges). Used to plant the outcome in the made-up
files and to check the chain. It shares no code with code/chain.py."""
import glob, os
from collections import defaultdict
import numpy as np
import pandas as pd

ISO = {"40": "AUT", "56": "BEL", "203": "CZE", "208": "DNK", "233": "EST", "246": "FIN", "250": "FRA", "276": "DEU",
       "300": "GRC", "348": "HUN", "372": "IRL", "380": "ITA", "440": "LTU", "528": "NLD", "578": "NOR", "616": "POL",
       "705": "SVN", "703": "SVK", "724": "ESP", "752": "SWE", "826": "GBR", "840": "USA"}
A2 = {"AT": "AUT", "BE": "BEL", "CZ": "CZE", "DK": "DNK", "EE": "EST", "FI": "FIN", "FR": "FRA", "DE": "DEU", "EL": "GRC",
      "HU": "HUN", "IE": "IRL", "IT": "ITA", "LT": "LTU", "NL": "NLD", "NO": "NOR", "PL": "POL", "SI": "SVN", "SK": "SVK",
      "ES": "ESP", "SE": "SWE"}
EXCLUDED = {1, 2, 3, 25, 35, 63, 95}
TRADABLE = set("ABCDEK")
CTRL = ["software", "robot", "offshor"]


def exposure_raw(inp, keep_excluded=False):
    m = pd.read_stata(os.path.join(inp, "frs", "mturk_mapping_matrix.dta"))
    ab = [c for c in m.columns if c not in ("application_id", "applications")]
    p = pd.Series(np.ones(len(m)) @ m[ab].values, index=ab)          # ten applications, weight 1
    cats = pd.read_csv(os.path.join(inp, "private", "task_categories.csv"))
    link = pd.read_csv(os.path.join(inp, "private", "ability_task_link.csv"))
    tasks = list(cats["task"])
    L = link.pivot(index="task", columns="ability", values="link").loc[tasks]
    L = L.loc[:, L.sum() > 0]
    nk = cats["category"].map(cats["category"].value_counts()).values
    W = L.values / nk[:, None]
    pv = p[L.columns].values
    out = []
    for f in sorted(glob.glob(os.path.join(inp, "piaac", "*.csv"))):
        d = pd.read_csv(f, dtype=str, keep_default_na=False)
        c = ISO.get(d["CNTRYID"].iloc[0])
        o = pd.to_numeric(d["ISCO2C"], errors="coerce")
        d = d[(o >= 1) & (o <= 96)].copy()
        d["o"] = o[(o >= 1) & (o <= 96)].astype(int)
        w = d["SPFWT0"].astype(float)
        X = d[tasks].apply(pd.to_numeric, errors="coerce")
        for t in tasks:
            if t.startswith("G_Q05"):
                X.loc[X[t].isna() & (d["G_Q04"] == "2"), t] = 1.0
        for occ, idx in d.groupby("o").groups.items():
            Xi, wi = X.loc[idx], w.loc[idx]
            f_t = np.array([np.nansum(Xi[t] * wi) / wi[Xi[t].notna()].sum() if Xi[t].notna().any() else np.nan for t in tasks])
            A = f_t @ W
            out.append({"country": c, "isco2": occ, "exposure_raw": float(A @ pv / A.sum())})
    s = pd.DataFrame(out).dropna()
    return s if keep_excluded else s[~s["isco2"].isin(EXCLUDED)].reset_index(drop=True)


def _links(inp, files):
    """Chain of crosswalk files as a dict: source code -> {isco4: share}, equal splits at each step."""
    maps = []
    for f in files:
        cw = pd.read_csv(os.path.join(inp, "employment", "crosswalks", f), dtype=str)
        dd = defaultdict(list)
        for a, b in zip(cw.iloc[:, 0], cw.iloc[:, 1]):
            dd[a.strip()].append(b.strip())
        maps.append(dd)
    def go(code):
        cur = {code: 1.0}
        for dd in maps:
            nxt = defaultdict(float)
            for c, s in cur.items():
                for t in dd.get(c, []):
                    nxt[t] += s / len(dd[c])
            cur = nxt
        return cur
    return go


def employment(inp):
    """{(country, isco2, year): [employment, tradable employment]}, annual mean over quarters or months."""
    tot = defaultdict(float)
    periods = defaultdict(set)
    def add(c, o, y, per, w, tradable):
        tot[(c, o, y, "e")] += w
        tot[(c, o, y, "t")] += w * tradable
        periods[(c, y)].add(per)
    for r in read(inp, "eu_lfs"):
        if r["ILOSTAT"] == "1" and r["COUNTRY"] in A2:
            add(A2[r["COUNTRY"]], int(r["ISCO3D"][:2]), int(r["YEAR"]), r["QUARTER"], float(r["COEFF"]), r["NACE1D"] in TRADABLE)
    cps_ind = dict(pd.read_csv(os.path.join(inp, "employment", "crosswalks", "cps_industry_nace.csv"), dtype=str).values)
    go = {2012: _links(inp, ["census2010_soc2010.csv", "soc2010_isco08.csv"]),
          2022: _links(inp, ["census2018_soc2018.csv", "soc2018_soc2010.csv", "soc2010_isco08.csv"])}
    for r in read(inp, "cps"):
        if r["PEMLR"] in ("1", "2"):
            y = int(r["HRYEAR4"])
            for code, sh in go[y](r["PTIO1OCD"]).items():
                add("USA", int(code[:2]), y, r["HRMONTH"], float(r["PWCMPWGT"]) * sh, cps_ind.get(r["PEIOIND"]) in TRADABLE)
    uk_ind = dict(pd.read_csv(os.path.join(inp, "employment", "crosswalks", "uk_sic_section.csv"), dtype=str).values)
    gu = {2012: (_links(inp, ["soc2010_isco08_uk.csv"]), "SOC10M"), 2022: (_links(inp, ["soc2020_isco08_uk.csv"]), "SOC20M")}
    for r in read(inp, "uk_lfs"):
        if r["ILODEFR"] == "1":
            y = int(r["YEAR"])
            g, col = gu[y]
            for code, sh in g(r[col]).items():
                add("GBR", int(code[:2]), y, r["QUARTER"], float(r["PWT"]) * sh, uk_ind.get(r["INDS07M"]) in TRADABLE)
    out = {}
    for (c, o, y, k), v in tot.items():
        out.setdefault((c, o, y), [0.0, 0.0])[0 if k == "e" else 1] = v / len(periods[(c, y)])
    return out


def read(inp, name):
    for f in sorted(glob.glob(os.path.join(inp, "employment", name, "*.csv"))):
        yield from pd.read_csv(f, dtype=str, keep_default_na=False).to_dict("records")


def controls(inp):
    us = pd.read_csv(os.path.join(inp, "controls", "us_occ_controls.csv"), dtype=str)
    go = _links(inp, ["census2010_soc2010.csv", "soc2010_isco08.csv"])
    num, den = defaultdict(lambda: np.zeros(3)), defaultdict(float)
    for r in us.to_dict("records"):
        for code, sh in go(r["census2010"]).items():
            w = float(r["fte"]) * sh
            num[int(code[:2])] += w * np.array([float(r[c]) for c in CTRL])
            den[int(code[:2])] += w
    return pd.DataFrame([dict(isco2=o, **dict(zip(CTRL, num[o] / den[o]))) for o in num])


def cells(inp):
    e = exposure_raw(inp)
    emp = employment(inp)
    rows = []
    for r in e.itertuples():
        a, b = emp.get((r.country, r.isco2, 2012)), emp.get((r.country, r.isco2, 2022))
        if a and b and a[0] > 0:
            rows.append({"country": r.country, "isco2": r.isco2, "exposure_raw": r.exposure_raw,
                         "growth_pct": 100 * (b[0] / a[0] - 1), "growth_log": np.log(b[0] / a[0]), "trade": a[1] / a[0]})
    s = pd.DataFrame(rows).merge(controls(inp), on="isco2", how="inner")
    return finish(s)


def finish(s):
    s = s.sort_values(["country", "isco2"]).reset_index(drop=True)
    s["exposure"] = (s["exposure_raw"] - s["exposure_raw"].min()) / (s["exposure_raw"].max() - s["exposure_raw"].min())
    s["isco1"] = s["isco2"] // 10
    return s


def ols(s, y, with_controls):
    import statsmodels.formula.api as smf
    f = f"{y} ~ exposure + C(country)" + (" + trade + software + robot + offshor + C(isco1)" if with_controls else "")
    m = smf.ols(f, data=s).fit(cov_type="HC1")
    return float(m.params["exposure"]), float(m.bse["exposure"]), int(m.nobs)
