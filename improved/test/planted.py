"""Planted errors (log/frozen.txt, P1 to P8): each must make at least one test fail.
python3 test/planted.py <made-up inputs> [<out folder>]"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_all  # noqa: E402

PLANTS = {
    "P1 IT occupations 25 and 35 kept (wrong filter)": {"excluded_isco2": [1, 2, 3, 63, 95]},
    "P2 unemployed counted as employed in the EU-LFS (wrong filter)": {"_eu_employed": ["1", "2"]},
    "P3 controls averaged without the US FTE weights (wrong weight)": {"control_weights": "none"},
    "P4 construction counted as tradable (wrong filter)": {"tradable_sections": ["A", "B", "C", "D", "E", "F", "K"]},
    "P5 exposure merged on occupation only, averaged over countries (wrong merge key)": {"expo_merge": "occ"},
    "P6 classical s.e., not HC1": {"se_type": "classical"},
    "P7 column 2 in log points, not percent change": {"growth_col2": "log"},
    "P8 PIAAC weights dropped (wrong weight)": {"use_weights": False},
}


def main(inp, out_dir):
    import json
    base = json.load(open(os.path.join(HERE, "..", "code", "settings.json")))
    lines, ok_all = [], True
    for name, ov in PLANTS.items():
        ov = dict(ov)
        if "_eu_employed" in ov:
            src = json.loads(json.dumps(base["employment_sources"]))
            src["eu_lfs"]["employed_value"] = ov.pop("_eu_employed")
            ov["employment_sources"] = src
        res = test_all.run_tests(inp, ov)
        failed = [r[0] for r in res if not r[3]]
        ok_all &= bool(failed)
        lines.append(f"{'CAUGHT' if failed else 'MISSED'}  {name}: {len(failed)} test(s) failed: {'; '.join(failed)[:300]}")
    os.makedirs(out_dir, exist_ok=True)
    open(os.path.join(out_dir, "planted.txt"), "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))
    return ok_all


if __name__ == "__main__":
    sys.exit(0 if main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "out") else 1)
