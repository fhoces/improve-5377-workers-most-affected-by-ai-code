"""Chain of Lane (OECD Artificial Intelligence Papers No. 26, 2024), Table A B.1 columns 1 and 2, written from the paper
and from the companion it sends the reader to (Georgieff and Hyee, OECD SEM WP 265, 2021).

Our code, never run on the authors' data. Each step names its place in the paper. Every open choice is a key of
settings.json. The exposure steps E1 to E4 follow the census project's code for the companion study (1835).
"""
import numpy as np
import pandas as pd

GEO2 = {"AT": "AUT", "BE": "BEL", "CZ": "CZE", "DK": "DNK", "EE": "EST", "FI": "FIN", "FR": "FRA", "DE": "DEU",
        "EL": "GRC", "GR": "GRC", "HU": "HUN", "IE": "IRL", "IT": "ITA", "LT": "LTU", "NL": "NLD", "NO": "NOR",
        "PL": "POL", "SI": "SVN", "SK": "SVK", "ES": "ESP", "SE": "SWE", "UK": "GBR", "GB": "GBR"}
MISSING_CODES = {"V", "D", "R", "N", ".", "", "nan", "9995", "9996", "9997", "9998", "9999"}


def _num(s):
    s = s.astype(str).str.strip()
    return pd.to_numeric(s.where(~s.isin(MISSING_CODES)), errors="coerce")


# E1. Exposure of each ability (Box 2.1, p. 19): sum over applications of the FRS matrix times the application weight.
def ability_progress(matrix, eff, cfg):
    m = matrix.copy()
    m["applications"] = m["applications"].astype(str).str.strip().str.lower()
    m = m[~m["applications"].isin([a.lower() for a in cfg["applications_excluded"]])]
    if cfg["eff_source"] == "file":
        e = eff.assign(applications=eff["applications"].astype(str).str.strip().str.lower())
        m = m.merge(e[["applications", "score"]], on="applications", how="left", validate="1:1")
        if m["score"].isna().any():
            raise SystemExit("STOP: an application has no score")
    else:
        m["score"] = 1.0
    abil = [c for c in m.columns if c not in ("application_id", "applications", "score")]
    p = m[abil].mul(m["score"], axis=0).sum(axis=0)
    return pd.Series(p.values, index=pd.Index(abil, name="ability"), name="progress")


# E2. Mean frequency of each PIAAC task by country and ISCO-08 two digits (Box 2.1; companion note 26).
def task_frequency(piaac, tasks, cfg):
    pc = cfg["piaac"]
    d = piaac.copy()
    d["country"] = d[pc["country"]].astype(str).str.strip().map(cfg["iso_numeric"])
    d["isco2"] = _num(d[pc["isco2"]])
    d = d[d["country"].notna() & d["isco2"].between(1, 96)]
    if cfg["employed_only"]:
        d = d[_num(d[pc["employed"]]) == 1]
    w = pd.to_numeric(d[pc["weight"]], errors="coerce") if cfg["use_weights"] else pd.Series(1.0, index=d.index)
    comp = _num(d[pc["computer"]])
    x = {}
    for t in tasks:
        v = _num(d[t])
        if cfg["ict_skip_as_never"] and t.startswith(pc["ict_items_prefix"]):
            v = v.where(~(v.isna() & (comp == 2)), 1.0)
        x[t] = v - 1 if cfg["answer_scale"] == "zero_4" else v
    x = pd.DataFrame(x, index=d.index)
    rows = []
    for (c, o), g in d.groupby(["country", "isco2"]):
        wg = w.loc[g.index]
        r = {"country": c, "isco2": int(o)}
        for t in tasks:
            v = x.loc[g.index, t]
            ok = v.notna() & wg.notna()
            r[t] = np.average(v[ok], weights=wg[ok]) if ok.any() else np.nan
        rows.append(r)
    return pd.DataFrame(rows)


# E3, E4. Ability intensity and exposure by cell (companion section 3.1.1, note 26).
def exposure(freq, link, categories, progress, cfg):
    cat = categories.set_index("task")["category"]
    n_k = cat.value_counts()
    lk = link[link["link"].astype(int) == 1]
    missing = sorted(set(lk["ability"]) - set(progress.index))
    if missing:
        raise SystemExit("STOP: abilities of the link not in the FRS matrix: " + ", ".join(missing))
    abilities = sorted(set(lk["ability"]))
    A = pd.DataFrame(0.0, index=freq.index, columns=abilities)
    for a in abilities:
        for t in lk.loc[lk["ability"] == a, "task"]:
            A[a] += freq[t] / n_k[cat[t]]
    num = A.mul(progress[abilities], axis=1).sum(axis=1)
    e = num / A.sum(axis=1) if cfg["normalise"] else num
    out = freq[["country", "isco2"]].assign(exposure_raw=e.values)
    if cfg["expo_merge"] == "occ":  # planted error P5 only: one value per occupation, averaged over countries
        out["exposure_raw"] = out.groupby("isco2")["exposure_raw"].transform("mean")
    return out


def _through_crosswalks(codes, crosswalks, cfg):
    """codes: Series of source codes indexed by row. Returns row, isco4 code, share of the row's weight."""
    cur = pd.DataFrame({"row": codes.index, "code": codes.astype(str).str.strip().values, "share": 1.0})
    for cw in crosswalks:
        cw = cw.astype(str).iloc[:, :2]
        cw.columns = ["code", "target"]
        cw = cw.assign(code=cw["code"].str.strip(), target=cw["target"].str.strip())
        if cfg["crosswalk_split"] == "first":
            cw = cw.drop_duplicates("code")
        cw = cw.assign(k=1.0 / cw.groupby("code")["target"].transform("size"))
        cur = cur.merge(cw, on="code", how="inner")
        cur = cur.assign(share=cur["share"] * cur["k"])[["row", "target", "share"]].rename(columns={"target": "code"})
    return cur


# Y1. Employment and tradable employment by country, ISCO-08 two digits and year, from person records (note 4).
def employment_from_records(rec, src, crosswalks, industry_map, cfg):
    d = rec.copy()
    if src.get("country"):
        c = d[src["country"]].astype(str).str.strip()
        d["country"] = c.map(GEO2).fillna(c)
    else:
        d["country"] = src["country_value"]
    d = d[d[src["employed"]].astype(str).str.strip().isin(src["employed_value"])]
    d["year"] = pd.to_numeric(d[src["year"]], errors="coerce")
    d["w"] = pd.to_numeric(d[src["weight"]], errors="coerce")
    ind = d[src["industry"]].astype(str).str.strip()
    if industry_map is not None:
        m = industry_map.astype(str)
        ind = ind.map(dict(zip(m.iloc[:, 0].str.strip(), m.iloc[:, 1].str.strip())))
    d["tradable"] = ind.isin(cfg["tradable_sections"]).astype(float)
    parts = []
    for y in cfg["years"]:
        g = d[d["year"] == y]
        occ = g[src["occ"][str(y)]].astype(str).str.strip()
        if src.get("occ_digits"):
            g = g.assign(isco2=pd.to_numeric(occ.str[:2], errors="coerce"), share=1.0)
        else:
            cur = _through_crosswalks(occ, crosswalks[str(y)], cfg)
            g = g.loc[cur["row"]].assign(isco2=pd.to_numeric(cur["code"].str[:2], errors="coerce").values,
                                         share=cur["share"].values)
        parts.append(g)
    d = pd.concat(parts)
    d = d[d["isco2"].between(1, 96)]
    d["wx"] = d["w"] * d["share"]
    d["wt"] = d["wx"] * d["tradable"]
    # Annual mean over every period of the country-year: a period with no record of the cell counts as zero.
    # (Second check, 28 Dec 2026: the mean was taken over the periods in which the cell appears.)
    n_per = d.groupby(["country", "year"])[src["period"]].nunique().rename("n_per")
    ann = d.groupby(["country", "isco2", "year"])[["wx", "wt"]].sum().join(n_per, on=["country", "year"])
    ann[["wx", "wt"]] = ann[["wx", "wt"]].div(ann["n_per"], axis=0)
    ann = ann.drop(columns="n_per").reset_index()
    return ann.rename(columns={"wx": "employment", "wt": "tradable_emp"}).astype({"isco2": int, "year": int})


def employment_from_eurostat(tab, cfg):
    """lfsa_egai2d in the SDMX-CSV layout (geo, isco08, age, sex, TIME_PERIOD, OBS_VALUE): free stand-in, no industry."""
    d = tab[tab["isco08"].astype(str).str.match(r"^OC\d\d$") & (tab["sex"] == "T") & (tab["age"] == cfg["eurostat_age"])]
    d = d.assign(country=d["geo"].map(GEO2), isco2=d["isco08"].str[2:].astype(int), year=d["TIME_PERIOD"].astype(int),
                 employment=pd.to_numeric(d["OBS_VALUE"], errors="coerce"), tradable_emp=np.nan)
    return d.loc[d["country"].notna(), ["country", "isco2", "year", "employment", "tradable_emp"]]


def growth_and_trade(emp, cfg):
    y0, y1 = cfg["years"]
    w = emp.pivot_table(index=["country", "isco2"], columns="year", values="employment").reset_index()
    t = emp[emp["year"] == cfg["trade_year"]].set_index(["country", "isco2"])
    w["growth_pct"] = 100 * (w[y1] / w[y0] - 1) if cfg["growth_col2"] == "percent" else 100 * np.log(w[y1] / w[y0])
    w["growth_log"] = np.log(w[y1] / w[y0])
    w["trade"] = (t["tradable_emp"] / t["employment"]).reindex(pd.MultiIndex.from_frame(w[["country", "isco2"]])).values
    return w[["country", "isco2", "growth_pct", "growth_log", "trade"]]


# X1. US occupation controls to ISCO-08 two digits, weighted by US FTE employment (companion notes 45 to 47).
def controls_by_isco2(us, crosswalks, cfg):
    cc = cfg["controls"]
    cur = _through_crosswalks(us[cc["occ"]], crosswalks, cfg)
    g = us.loc[cur["row"]].assign(isco2=pd.to_numeric(cur["code"].str[:2], errors="coerce").values, share=cur["share"].values)
    fte = pd.to_numeric(g[cc["fte"]], errors="coerce") if cfg["control_weights"] == "fte" else 1.0
    g = g.assign(wt=fte * g["share"])
    out = {}
    for col in cc["columns"]:
        v = pd.to_numeric(g[col], errors="coerce")
        ok = v.notna()
        out[col] = (v[ok] * g.loc[ok, "wt"]).groupby(g.loc[ok, "isco2"]).sum() / g.loc[ok, "wt"].groupby(g.loc[ok, "isco2"]).sum()
    return pd.DataFrame(out).rename_axis("isco2").reset_index().astype({"isco2": int})


# S1, E5. Sample and scaling.
def assemble(expo, gt, ctrl, cfg):
    allc = expo.merge(gt, on=["country", "isco2"], how="outer").merge(ctrl, on="isco2", how="left")
    allc = allc[allc["country"].isin(cfg["countries"])]
    bad = sorted(set(allc["isco2"].dropna().astype(int)) - set(cfg["isco08_groups"]))
    if bad:
        raise SystemExit("STOP: codes that are not ISCO-08 sub-major groups: " + ", ".join(map(str, bad)))
    need = ["exposure_raw", "growth_pct", "trade"] + cfg["controls"]["columns"]
    inside = allc[~allc["isco2"].isin(cfg["excluded_isco2"])]
    s = inside.dropna(subset=need).copy()
    dropped = inside[inside[need].isna().any(axis=1)][["country", "isco2"]]
    base = s if cfg["scale_over"] == "sample" else allc.dropna(subset=["exposure_raw"])
    lo, hi = base["exposure_raw"].min(), base["exposure_raw"].max()
    s["exposure"] = (s["exposure_raw"] - lo) / (hi - lo)
    if cfg["scale_controls"] == "z":
        for c in ["trade"] + cfg["controls"]["columns"]:
            s[c] = (s[c] - s[c].mean()) / s[c].std()
    s["isco1"] = (s["isco2"] // 10).astype(int)
    return s.sort_values(["country", "isco2"]).reset_index(drop=True), dropped


# R1. Equation p. 28: OLS, country fixed effects, robust (HC1) standard errors, unweighted.
def regress(s, y, controls, isco1, cfg):
    parts = [s[["exposure"] + controls].astype(float)]
    if isco1:
        parts.append(pd.get_dummies(s["isco1"], prefix="o", drop_first=True, dtype=float))
    parts.append(pd.get_dummies(s["country"], dtype=float))
    X = pd.concat(parts, axis=1).values
    yv = s[y].values.astype(float)
    n, k = X.shape
    XtX_inv = np.linalg.pinv(X.T @ X)
    b = XtX_inv @ X.T @ yv
    u = yv - X @ b
    if cfg["se_type"] == "HC1":
        V = XtX_inv @ ((X * u[:, None] ** 2).T @ X) @ XtX_inv * n / (n - k)
    else:
        V = XtX_inv * (u @ u) / (n - k)
    r2 = 1 - (u @ u) / ((yv - yv.mean()) @ (yv - yv.mean()))
    return {"coef": float(b[0]), "se": float(np.sqrt(V[0, 0])), "n": int(n), "r2": float(r2)}


def table_ab1(s, cfg):
    ctrl = ["trade"] + cfg["controls"]["columns"]
    out = {}
    for col, y in (("col1", "growth_log"), ("col2", "growth_pct")):
        out[col + "_without"] = regress(s, y, [], cfg["nocontrol_has_isco1"], cfg)
        out[col + "_with"] = regress(s, y, ctrl, True, cfg)
    out["sd_exposure"] = float(s["exposure"].std(ddof=cfg["sd_ddof"]))
    out["headline"] = out["sd_exposure"] * out["col2_with"]["coef"]
    return out
