"""Made-up inputs that look like the real ones (column names, codes, blanks, quarters and months, sizes as the paper and
the public documentation describe). python3 test/make_fake.py <real FRS matrix .dta> <out folder> [seed]

Made-up data never count as a result. The outcome of each sample cell is planted from the exposure and controls that
the test's own code computes (test/independent.py): growth = country effect + 50 * exposure + controls + one-digit
occupation effect + noise. 22 countries * 36 occupations = 792 cells, of which 6 lack a 2012 count (786 kept, as in
the paper's N).
"""
import os, shutil, sys
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import independent as ind  # noqa: E402

PIAAC_ITEMS = (["F_Q02a", "F_Q02b", "F_Q02c", "F_Q02d", "F_Q02e", "F_Q03a", "F_Q03b", "F_Q03c", "F_Q04a", "F_Q04b",
                "F_Q05a", "F_Q05b", "F_Q06b", "F_Q06c"] + [f"G_Q01{c}" for c in "abcdefgh"] + [f"G_Q02{c}" for c in "abcd"]
               + [f"G_Q03{c}" for c in "bcdfgh"] + [f"G_Q05{c}" for c in "acdefgh"])
LOST = ["controlprecision", "multilimbcoordination", "responseorientation", "reactiontime", "speedoflimbmovement",
        "explosivestrength", "extentflexibility", "dynamicflexibility", "grossbodycoordination", "grossbodyequilibrium",
        "farvision", "nightvision", "peripheralvision", "glaresensitivity", "hearingsensitivity", "auditoryattention",
        "soundlocalization"]
NUM = {v: k for k, v in ind.ISO.items()}
TO2 = {v: k for k, v in ind.A2.items()}
ISCO2 = [1, 2, 3, 11, 12, 13, 14, 21, 22, 23, 24, 25, 26, 31, 32, 33, 34, 35, 41, 42, 43, 44, 51, 52, 53, 54, 61, 62,
         63, 71, 72, 73, 74, 75, 81, 82, 83, 91, 92, 93, 94, 95, 96]
BETA, GAMMA = 50.0, {"trade": 20.0, "software": 0.10, "robot": -0.08, "offshor": 3.0}
# industries: one tradable section, construction (F, not tradable) and trade (G); CPS and UK codes for each
CPS_IND = {"A": "0170", "C": "1070", "K": "6870", "F": "0770", "G": "4670"}
UK_IND = {"A": "1", "C": "3", "K": "11", "F": "6", "G": "7"}


def main(frs, out, seed=11):
    rng = np.random.default_rng(seed)
    if os.path.exists(out):
        shutil.rmtree(out)
    for sub in ("frs", "private", "piaac", "controls", "employment/eu_lfs", "employment/cps", "employment/uk_lfs",
                "employment/crosswalks"):
        os.makedirs(os.path.join(out, sub))
    shutil.copy(frs, os.path.join(out, "frs", "mturk_mapping_matrix.dta"))
    abil = [c for c in pd.read_stata(frs).columns if c not in ("application_id", "applications")]

    # Private pieces of the companion, made up: 33 of the 39 items in 12 groups, a 0/1 link of 35 abilities.
    tasks = sorted(rng.choice(PIAAC_ITEMS, 33, replace=False).tolist())
    cats = np.concatenate([np.arange(12), rng.integers(0, 12, 21)])
    rng.shuffle(cats)
    pd.DataFrame({"task": tasks, "category": [f"group_{c + 1:02d}" for c in cats]}).to_csv(
        os.path.join(out, "private", "task_categories.csv"), index=False)
    kept = [a for a in abil if a not in LOST]
    lk = pd.DataFrame([(a, t, int(rng.random() < 0.3)) for a in kept for t in tasks], columns=["ability", "task", "link"])
    for a in kept:
        if lk.loc[lk.ability == a, "link"].sum() == 0:
            lk.loc[(lk.ability == a) & (lk.task == tasks[0]), "link"] = 1
    lk.to_csv(os.path.join(out, "private", "ability_task_link.csv"), index=False)

    # PIAAC-like person files, one per country, with blanks, valid skips and non-response codes; profiles differ by
    # country too, so that an exposure averaged over countries (planted error P5) moves the result.
    occ_level = {(o, t): 3.0 + 0.6 * rng.normal() for o in ISCO2 for t in PIAAC_ITEMS}
    for c, num in NUM.items():
        n = int(rng.integers(1100, 1500))
        isco = rng.choice(ISCO2, n).astype(object)
        isco[rng.random(n) < 0.12] = "9996"
        isco[rng.random(n) < 0.06] = "9995"
        d = pd.DataFrame({"CNTRYID": num, "CNTRYID_E": num, "SPFWT0": rng.uniform(50, 900, n).round(6), "ISCO2C": isco,
                          "C_D05": rng.choice(["1", "1", "1", "2", "3"], n)})
        d["G_Q04"] = np.where(rng.random(n) < 0.6, "1", "2")
        shift = {t: 0.5 * rng.normal() for t in PIAAC_ITEMS}
        for t in PIAAC_ITEMS:
            lev = np.array([occ_level.get((o, t), 3.0) + shift[t] if not isinstance(o, str) else 3.0 for o in isco])
            v = np.clip(np.round(lev + rng.normal(0, 1.2, n)), 1, 5).astype(int).astype(str).astype(object)
            v[rng.random(n) < 0.03] = "N"
            if t.startswith("G_Q05"):
                v[d["G_Q04"].values == "2"] = "V"
            d[t] = v
        d.loc[d["ISCO2C"] == "9996", PIAAC_ITEMS + ["G_Q04"]] = "V"
        d.to_csv(os.path.join(out, "piaac", f"prg{c.lower()}p1.csv"), index=False)

    # Crosswalks (each code links to two codes of the same two-digit group) and industry maps.
    cen10 = {o: [f"{o:02d}{k}0" for k in range(3)] for o in ISCO2}
    cen18 = {o: [f"{o:02d}{k}5" for k in range(3)] for o in ISCO2}
    soc10 = {o: [f"{10 + o // 10}-{o:02d}{k}0" for k in range(2)] for o in ISCO2}
    soc18 = {o: [f"{10 + o // 10}-{o:02d}{k}8" for k in range(2)] for o in ISCO2}
    uk10 = {o: [f"{o:02d}{k}3" for k in range(3)] for o in ISCO2}
    uk20 = {o: [f"{o:02d}{k}7" for k in range(3)] for o in ISCO2}
    w = lambda rows, cols, f: pd.DataFrame(rows, columns=cols).to_csv(os.path.join(out, "employment", "crosswalks", f), index=False)
    w([(a, b) for o in ISCO2 for a in cen10[o] for b in soc10[o]], ["census2010", "soc2010"], "census2010_soc2010.csv")
    w([(a, b) for o in ISCO2 for a in cen18[o] for b in soc18[o]], ["census2018", "soc2018"], "census2018_soc2018.csv")
    w([(a, soc10[o][i % 2]) for o in ISCO2 for i, a in enumerate(soc18[o])], ["soc2018", "soc2010"], "soc2018_soc2010.csv")
    w([(a, f"{o:02d}{k}1") for o in ISCO2 for a in soc10[o] for k in range(2)], ["soc2010", "isco08"], "soc2010_isco08.csv")
    w([(a, f"{o:02d}{k}2") for o in ISCO2 for a in uk10[o] for k in range(2)], ["soc2010", "isco08"], "soc2010_isco08_uk.csv")
    w([(a, f"{o:02d}{k}2") for o in ISCO2 for a in uk20[o] for k in range(2)], ["soc2020", "isco08"], "soc2020_isco08_uk.csv")
    w([(v, k) for k, v in CPS_IND.items()], ["ind", "nace_section"], "cps_industry_nace.csv")
    w([(v, k) for k, v in UK_IND.items()], ["inds07m", "sic_section"], "uk_sic_section.csv")

    # US occupation controls (Webb software and robot percentiles, offshorability index, FTE employment).
    pd.DataFrame([(a, round(rng.uniform(1, 100), 2), round(rng.uniform(1, 100), 2), round(rng.normal(0, 1), 4),
                   int(rng.uniform(1000, 500000))) for o in ISCO2 for a in cen10[o]],
                 columns=["census2010", "software", "robot", "offshor", "fte"]).to_csv(
        os.path.join(out, "controls", "us_occ_controls.csv"), index=False)
    ctrl = ind.controls(out).set_index("isco2")

    # The sample: cells with exposure, minus 6 cells with no 2012 count. Outcome planted on the independent cells.
    e = ind.exposure_raw(out)
    gone = set(map(tuple, e.sample(6, random_state=seed)[["country", "isco2"]].values))
    s = e[[(c, o) not in gone for c, o in zip(e.country, e.isco2)]].copy()
    s["trade"] = rng.uniform(0.05, 0.8, len(s))
    s = ind.finish(s.join(ctrl, on="isco2"))
    cfe = {c: rng.normal(5, 4) for c in NUM}
    ofe = {k: rng.normal(0, 6) for k in range(10)}
    s["growth_pct"] = (s["country"].map(cfe) + BETA * s["exposure"] + sum(g * s[k] for k, g in GAMMA.items())
                       + s["isco1"].map(ofe) + rng.normal(0, 5, len(s)))
    plant = {(r.country, r.isco2): (r.growth_pct, r.trade) for r in s.itertuples()}

    eu, cps, uk = [], [], []
    for c in NUM:
        for o in ISCO2:
            base = float(rng.uniform(20, 400)) * 1000
            g, tr = plant.get((c, o), (float(rng.normal(10, 25)), float(rng.uniform(0.05, 0.8))))
            con = float(rng.uniform(0.05, 0.3)) * (1 - tr)
            sec_t = "ACK"[o % 3]
            for yr, tot in ((2012, base), (2022, base * (1 + g / 100))):
                if yr == 2012 and (c, o) in gone:
                    continue
                shares = {sec_t: tr, "F": con, "G": 1 - tr - con}
                if c in TO2 or (c == "GBR" and yr == 2012):
                    country = TO2.get(c, "UK")
                    f = 1.0 if c != "GBR" else float(rng.uniform(0.7, 1.3))  # EU-LFS copy of the UK, 2012: not used
                    for q in ("1", "2", "3", "4"):
                        for sec, sh in shares.items():
                            for i in range(2):
                                eu.append((country, yr, q, "1", f"{o:02d}{i}", sec, round(tot * sh / 2 * f, 4)))
                        eu.append((country, yr, q, "2", f"{o:02d}0", "G", 5000.0))
                        eu.append((country, yr, q, "3", "", "", 9000.0))
                if c == "USA":
                    codes = cen10[o] if yr == 2012 else cen18[o]
                    for m in range(1, 13):
                        for sec, sh in shares.items():
                            for code in codes:
                                cps.append((yr, m, "1", code, CPS_IND[sec], round(tot * sh / 3, 4)))
                        cps.append((yr, m, "4", codes[0], CPS_IND["G"], 9999.0))
                if c == "GBR":
                    codes = uk10[o] if yr == 2012 else uk20[o]
                    col = "SOC10M" if yr == 2012 else "SOC20M"
                    for q in ("1", "2", "3", "4"):
                        for sec, sh in shares.items():
                            for code in codes:
                                uk.append({"YEAR": yr, "QUARTER": q, "ILODEFR": "1", col: code, "INDS07M": UK_IND[sec],
                                           "PWT": round(tot * sh / 3, 4)})
                        uk.append({"YEAR": yr, "QUARTER": q, "ILODEFR": "2", col: codes[0], "INDS07M": "7", "PWT": 8000.0})
    pd.DataFrame(eu, columns=["COUNTRY", "YEAR", "QUARTER", "ILOSTAT", "ISCO3D", "NACE1D", "COEFF"]).to_csv(
        os.path.join(out, "employment", "eu_lfs", "eulfs_made_up.csv"), index=False)
    pd.DataFrame(cps, columns=["HRYEAR4", "HRMONTH", "PEMLR", "PTIO1OCD", "PEIOIND", "PWCMPWGT"]).to_csv(
        os.path.join(out, "employment", "cps", "cps_made_up.csv"), index=False)
    pd.DataFrame(uk, columns=["YEAR", "QUARTER", "ILODEFR", "SOC10M", "SOC20M", "INDS07M", "PWT"]).to_csv(
        os.path.join(out, "employment", "uk_lfs", "uklfs_made_up.csv"), index=False)
    s.to_csv(os.path.join(out, "planted_cells.csv"), index=False)
    print(f"made-up inputs in {out}: {len(s)} sample cells; slope planted {BETA}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 11)
