"""One command for the whole chain: python3 code/run_all.py <inputs folder> [<out folder>] [<settings.json>]

Layout of the inputs folder (see IMPROVEMENT-REPORT.md, section 7):
  frs/mturk_mapping_matrix.dta        public (github.com/AIOE-Data/AIOE, Input/)
  private/task_categories.csv         task,category              (companion's PIAAC tasks in groups; not public)
  private/ability_task_link.csv       ability,task,link          (companion's link of abilities to tasks; not public)
  private/eff_progress.csv            applications,score         (only if eff_source = file; not public)
  piaac/*.csv                         PIAAC files with two-digit ISCO for the 22 countries
  employment/eu_lfs/*.csv             EU-LFS records (application)  or  employment/eurostat/lfsa_egai2d.csv (free stand-in)
  employment/cps/*.csv, employment/uk_lfs/*.csv, employment/crosswalks/*.csv
  controls/us_occ_controls.csv        Webb (2020) software and robots, Autor and Dorn (2013) offshorability, US FTE
"""
import glob, json, os, sys
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import chain  # noqa: E402


def need(path):
    if not glob.glob(path):
        raise SystemExit(f"STOP: input missing: {path}")
    return sorted(glob.glob(path))


def read_csvs(pattern, cols=None):
    return pd.concat([pd.read_csv(f, dtype=str, usecols=cols, keep_default_na=False) for f in need(pattern)],
                     ignore_index=True)


def main(inp, out, cfg_path=os.path.join(HERE, "settings.json")):
    cfg = json.load(open(cfg_path))
    j = lambda *p: os.path.join(inp, *p)
    cw = lambda f: pd.read_csv(need(j("employment", "crosswalks", f))[0], dtype=str)

    # Exposure (E1 to E5)
    matrix = pd.read_stata(need(j("frs", "mturk_mapping_matrix.dta"))[0])
    eff = pd.read_csv(need(j("private", "eff_progress.csv"))[0]) if cfg["eff_source"] == "file" else None
    cats = pd.read_csv(need(j("private", "task_categories.csv"))[0], dtype=str)
    link = pd.read_csv(need(j("private", "ability_task_link.csv"))[0], dtype=str)
    tasks = list(cats["task"])
    pc = cfg["piaac"]
    piaac = read_csvs(j("piaac", "*.csv"), cols=lambda c: c in set(tasks) | {pc["country"], pc["isco2"], pc["weight"], pc["computer"], pc["employed"]})
    expo = chain.exposure(chain.task_frequency(piaac, tasks, cfg), link, cats, chain.ability_progress(matrix, eff, cfg), cfg)

    # Employment (Y1, Y2)
    srcs = cfg["employment_sources"]
    parts = []
    if cfg["eu_lfs_source"] == "eurostat_lfsa_egai2d":
        parts.append(chain.employment_from_eurostat(pd.read_csv(need(j("employment", "eurostat", "lfsa_egai2d.csv"))[0], dtype=str), cfg))
    else:
        parts.append(chain.employment_from_records(read_csvs(j("employment", "eu_lfs", "*.csv")), srcs["eu_lfs"], None, None, cfg))
    for name in ("cps", "uk_lfs"):
        src = srcs[name]
        cws = {y: [cw(f) for f in fs] for y, fs in src["crosswalk"].items() if int(y) in cfg["years"]}
        imap = cw(src["industry_map"]) if src["industry_map"] else None
        parts.append(chain.employment_from_records(read_csvs(j("employment", name, "*.csv")), src, cws, imap, cfg))
    eu, us, uk = parts
    if cfg["uk_2012_source"] == "uk_lfs":
        eu = eu[eu["country"] != "GBR"]
    else:
        uk = uk[uk["year"] != cfg["years"][0]]
        eu = eu[(eu["country"] != "GBR") | (eu["year"] == cfg["years"][0])]
    emp = pd.concat([eu, us, uk], ignore_index=True)
    gt = chain.growth_and_trade(emp, cfg)

    # Controls (X1)
    cc = cfg["controls"]
    us_ctrl = pd.read_csv(need(j("controls", cc["file"]))[0], dtype=str)
    ctrl = chain.controls_by_isco2(us_ctrl, [cw(f) for f in cc["crosswalk"]], cfg)

    s, dropped = chain.assemble(expo, gt, ctrl, cfg)
    res = chain.table_ab1(s, cfg)
    os.makedirs(out, exist_ok=True)
    s.to_csv(os.path.join(out, "cells.csv"), index=False)
    dropped.to_csv(os.path.join(out, "cells_dropped.csv"), index=False)
    json.dump(res, open(os.path.join(out, "table_ab1.json"), "w"), indent=1)
    lines = [f"{k:13s} coef {v['coef']:.5f}  se {v['se']:.5f}  N {v['n']}  R2 {v['r2']:.3f}" for k, v in res.items() if isinstance(v, dict)]
    lines.append(f"cells dropped for a missing variable: {len(dropped)}")
    lines.append(f"s.d. of exposure: {res['sd_exposure']:.4f}; times column 2 with controls: {res['headline']:.3f}")
    open(os.path.join(out, "table_ab1.txt"), "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))
    return res, s


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("usage: python3 code/run_all.py <inputs folder> [<out folder>] [<settings.json>]")
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "out",
         sys.argv[3] if len(sys.argv) > 3 else os.path.join(HERE, "settings.json"))
