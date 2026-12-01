#!/bin/bash
# M13 冻结前开发集工程预跑（登记 §5）：每个数据集第 1 名被试，4 臂 × 2 管线 + 负对照，只输出工程标记（不算 AUC）
set -uo pipefail
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 HF_HUB_OFFLINE=1
export MNE_DATA=${DATA_DIR}/mne_data MOABB_RESULTS=/tmp/moabb_results
export MOABB_DOWNLOAD_PROVIDER=upstream
cd ${PROJECT_ROOT}/m13-p300-split
PY=${RUNNER_DIR}/venvs/moabb/bin/python
mkdir -p devprerun
for ds in ${1:-BNCI2014_008 BNCI2014_009 BI2013a BNCI2015_003 Huebner2017 Lee2019_ERP}; do
  s=$($PY -c "import moabb.datasets as D;print(getattr(D,'$ds')().subject_list[0])")
  echo "== $ds subject $s $(date -u +%T)"
  $PY audit.py $ds $s devprerun/$ds-main.json --engineering 2>&1 | grep -v -i warn | tail -3 || echo "main rc fail"
  $PY audit.py $ds $s devprerun/$ds-null.json --engineering --null 2>&1 | grep -v -i warn | tail -3 || echo "null rc fail"
done
$PY - <<'PY'
import json, glob
for f in sorted(glob.glob("devprerun/*.json")):
    d = json.load(open(f))
    print(f, "win_s", round(d["win_s"], 4), "sfreq", d["sfreq"], "max_rss_gb", d.get("max_rss_gb"))
    for sk, sv in d["sessions"].items():
        bad, skipped = [], []
        def walk(prefix, dd):
            for k, r in dd.items():
                if isinstance(r, dict) and "flags_any_constant_scores" in r:
                    if r["flags_any_constant_scores"] or r["flags_any_nonfinite"]:
                        bad.append((prefix + k, r["flags_any_constant_scores"], r["flags_any_nonfinite"]))
                    if r.get("n_skipped_small_train"):  # §4：训练某类 < 10 的折不拟合，只从该次分析排除
                        skipped.append((prefix + k, r["n_skipped_small_train"], r["train_min_class"]))
                elif isinstance(r, dict) and k.startswith("null"):
                    walk(k + ":", r)
        walk("", sv)
        print("  session", sk, "n", sv.get("n"), "chars", sv.get("n_chars"), "excluded_runs", sv.get("excluded_runs"),
              sv.get("excluded", ""), "flags", bad or "none", "skipped_small_train", skipped or "none")
        for rk, rv in sv.get("runs", {}).items():
            print("    run", rk, "gap_ge_win", rv.get("boundary_gap_ge_win")) if rv.get("boundary_gap_ge_win") is False else None
            if not (rv["A_multiple"] and rv["B_boundary_gaps"] and rv["C_target_count"]):
                print("    run", rk, rv)
PY
