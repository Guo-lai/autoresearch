"""Fill paper/RESULTS.md from results/aggregate.json (numbers only machine-copied). Sections 7 (replication) and 8 (prediction check) left for later / other model."""
import json, collections
from pathlib import Path
d = json.load(open("results/aggregate.json"))
f = lambda x: "—" if x is None else (f"{x:+.2e}" if abs(x) < 1e-4 else f"{x:+.4f}") if abs(x) < 0.1 else f"{x:.4f}"
ci = lambda c: "无区间" if not c else "[" + ", ".join(f"{v:+.2e}" if abs(v) < 1e-4 else f"{v:+.4f}" for v in c) + "]"
CN = {"negligible": "虚高可忽略（2B）", "positive_undetermined": "有正向差异，量级未定（2C）", "substantial": "有实质虚高（2A）",
      "insufficient": "样本不足、无判定", "uncertain": "不确定（2E）"}
cn = lambda c: CN.get(c, c)
DS = ["BNCI2014_008", "BNCI2014_009", "BI2013a", "BNCI2015_003", "Huebner2017", "Lee2019_ERP"]
runs = collections.Counter(r["dataset"] for r in d["excluded_runs"])
sess = collections.Counter(r["dataset"] for r in d["excluded_sessions"])
def arms(ds, p):
    xs = [v[p]["arms"] for v in d["subjects"].get(ds, {}).values() if p in v]
    return (sum(a["R"] for a in xs) / len(xs), sum(a["C"] for a in xs) / len(xs)) if xs else (None, None)
L = []
w = L.append
w("# M13 结果页（揭盲后按 RESULTS_TEMPLATE.md 填写；数字由 results/make_results_page.py 从 results/aggregate.json 生成）\n")
w("**本页为揭盲后结果定稿（11-11 08:3x UTC+8）**：主数字经 agy <run-id>（不经符号链接桥接、从单被试原始文件独立重算）核对：225 个链接目标、名单、sha256 与 inode 全对，合并区间端点与 aggregate.json 差 < 2e-17，判定类别全同。§4 训练量与测试折试次表由本脚本从单被试结果文件提取；第 8 节对照判断由非 Claude 复核方给出（执行方不打分）。判定一律用未舍入值（results/aggregate.json）。\n")
w("## 0. 元信息\n\n| 项 | 值 |\n|---|---|")
w("| 揭盲时间（UTC+8） | 11-11 04:12（results/aggregate.json 写出时刻 2026-11-10T20:12:05Z） |")
w("| FROZEN.json sha256 | 702ddcf32cf118b92940b13e69841293377275f0a7fa05dfd350d7671bdc133b |")
w("| PRERUN.json sha256 | 5d51c45c8285735d8a5230c70ced3bf487f991b6574f47a15c46cd48096d1808 |")
w("| 正式运行作业（runner） | 20261109T024913Z-d69e50；补跑：无（12-main 按 DEVIATIONS 第 7 条第 3 点停止，第 14 条） |")
w("| 资源分支 | 第 7/12/13 条的补跑分支均未执行（无补跑提交）；重建后配置单值见 formal/attempts_postrun.tsv 表头 |")
w("| 汇总命令 | `aggregate.py results/agg_input results/aggregate.json --missing formal/missing_postrun.json`（不带 --report-despite-anomaly）；agg_input 是 formal/ 的符号链接平铺（DEVIATIONS 第 15 条）。按模板原命令 `aggregate.py formal/ …` 首次运行 rc=2（布局不符，无分数），原样留存 |")
w(f"| aggregate.py 退出码 | 0 |\n| aggregate 输出 status | {d['status']} |")
w("| 软件版本 | mne 1.13.2、moabb 1.7.2、scikit-learn 1.9.1、pyriemann 0.12 |\n")
w("## 1. 负对照门\n\n依据类别：按事先固定的方案（§7）。\n")
w("| 管线 | 合并 Δ | 合并 AUC(R) | 合并 AUC(C) | 任一主合并数据集超单数据集门 | 判 |\n|---|---|---|---|---|---|")
for p in ("P1", "P2"):
    g = d["gate"][p]
    w(f"| {p} | {f(g['delta'])} | {g['arms']['R']:.4f} | {g['arms']['C']:.4f} | {'是 ' + str(g['dataset_anomalies']) if g['dataset_anomalies'] else '否'} | {'异常' if g['anomaly'] else '通过'} |")
w("\n分支 1A：负对照通过（两条管线、全部主合并数据集均未超门）。BNCI2015_003（只单独报告）单数据集门：" +
  ("未超" if not d["standalone"]["BNCI2015_003"]["P1"]["control_anomaly"] and not d["standalone"]["BNCI2015_003"]["P2"]["control_anomaly"] else "超门") + "。\n")
w("## 2. 主问题 Q1：AUC(R) − AUC(C) 的等权合并\n\n依据类别：按事先固定的方案（§6；两条管线各判一次，Bonferroni m=2，各用双侧 97.5% 区间；bootstrap 10000 次，种子 20261108，按数据集分层、被试层有放回重抽，重抽离差乘 √(n/(n−1))）。\n")
w(f"进入主合并的数据集：{'、'.join(d['pooled_datasets'])}（5 个；BNCI2015_003 有效被试 1 人，只单独报告，DEVIATIONS 第 5 条）。\n")
w("| 管线 | 主合并数据集数 | 等权合并 Δ | 97.5% 区间 [L, U] | 判定（stats.classify） |\n|---|---|---|---|---|")
for p in ("P1", "P2"):
    m = d["main"][p]
    w(f"| {p} | {len(m['n'])} | {f(m['mean'])} | {ci(m['ci'])} | {cn(m['class'])} |")
w("\n两条管线都落在分支 2B。推断范围是本次纳入主合并的五个数据集与这两条管线。\n")
w("- 评测范围限定（§8）：Lee2019_ERP、BNCI2015_003 合并了离线训练与在线测试 run，R、C 的训练/测试折均混有两个阶段；AUC(C) 不代表原协议「训练 run → 测试 run」的跨阶段在线泛化。这两个数据集的 Δ 仅解释为 MOABB 默认评测口径下的差，两阶段状态与基线差异可以进入 R−C，不据此评价原论文在线系统是否有泄漏。\n")
w("### 分支 2B「虚高可忽略」：L > −0.01 且 U < 0.01（P1、P2）\n")
w("- 允许说（§8 原文）：「所选数据集的等权平均差异实用等效于 0（±0.01）」。")
w("- 不允许说（§8 原文）：不可推广到更长窗 / 更短 ISI 的数据集；不可说认证了 MOABB 全部 P300 结果。")
w("- 2F 异质性保护：无任一数据集单独判为「有实质虚高」，未触发（heterogeneity_warning："
  f"P1 {d['main']['P1']['heterogeneity_warning']}，P2 {d['main']['P2']['heterogeneity_warning']}）。照实另列：BI2013a 的 P2 单数据集判定为「有正向差异，量级未定」（见 4.1），不构成 §6 的异质性保护条件，也不据此改写合并结论。\n")
w("## 3. 次指标：字符内 R − C\n\n依据类别：按事先固定的方案计算，解读属探索性。字符内 AUC 在每个「测试折 × 试次」格内计算，仅保留两类都有的格，所有有效格等权平均。R 的格只含该试次约 1/5 的闪烁，C 的格是完整试次，两者精度不同。本项不套主判定类别。按模板事先写定的处理（主判定非「有实质虚高」时只报数值、不写机制句），本节不写 §8 机制句。\n")
w("| 管线 | 进入合并的数据集 | 字符内 R − C 均值 | 97.5% 区间 | 区间与 0 |\n|---|---|---|---|---|")
for p in ("P1", "P2"):
    x = d["secondary"]["within_char"][p]; c = x["ci"]
    rel = "无区间" if not c else "整体 > 0" if c[0] > 0 else "整体 < 0" if c[1] < 0 else "含 0"
    w(f"| {p} | {len(x['n'])} 个 | {f(x['mean'])} | {ci(c)} | {rel} |")
w("\n## 4. 各数据集表\n\n### 4.1 主指标\n")
for p in ("P1", "P2"):
    w(f"\n**{p}**\n\n| 数据集 | 进主合并 | 有效被试 n | 缺失被试 | 排除会话 / run | AUC(R) 均值 | AUC(C) 均值 | Δ 均值 | 97.5% 区间 | 判定 | 负对照单数据集 Δ |\n|---|---|---|---|---|---|---|---|---|---|---|")
    for ds in DS:
        info = d["datasets"][ds]; r, c = arms(ds, p)
        pd = d["main"][p]["per_dataset"].get(ds) or d["standalone"].get(ds, {}).get(p)
        miss = "、".join(f"{m['subject']}（{'/'.join(m['files'])}，正式运行作业错误，按第 7 条第 3 点停止；缺失可能与资源需求相关、非随机，DEVIATIONS 第 6、14 条）" for m in d["missing"] if m["dataset"] == ds) or "—"
        exs = [str(e["subject"]) for e in d["excluded_subjects"] if e["dataset"] == ds]
        exd = (f"会话 {sess[ds]}" + (f"（整人排除被试 {'、'.join(exs)}）" if exs else "") + f" / run {runs[ds]}") if sess[ds] or runs[ds] else "—"
        gd = d["gate_datasets"][ds][p]
        w(f"| {ds} | {'是' if info['in_main_pool'] else '否（' + str(info['reason']) + '）'} | {info['n']} | {miss} | {exd} | {r:.4f} | {c:.4f} | {f(pd['mean'])} | {ci(pd['ci'])} | {cn(pd['class'])} | {f(gd['delta'])} |")
w("\n单数据集区间按登记 §6 用 t/z 校正（离差 × √(n/(n−1)) × t(n−1, 0.9875)/z(0.9875)）；009 三折敏感性用该单数据集区间。BI2013a 的 P2 单数据集量级未定（2C）。\n")
EXCL = {(r["dataset"], str(r["subject"]), str(r["session"])) for r in d["excluded_sessions"]}
def train_test_table():
    """§4：每臂平均训练集大小、测试折平均试次数。读 results/agg_input/<ds>-s<subj>-main.json（与汇总同一批文件），
    只取 aggregate.json 里出现的被试、去掉 excluded_sessions，会话内取文件里的 train_size_mean / test_chars_mean，
    先在被试内对会话求均值、再对被试等权平均（与主指标同一加权）。"""
    rows = []
    for ds in DS:
        acc = collections.defaultdict(list)
        n_sess = 0
        for subj in d["subjects"].get(ds, {}):
            rec = json.load(open(f"results/agg_input/{ds}-s{subj}-main.json"))
            per = collections.defaultdict(list)
            for ses, sv in rec["sessions"].items():
                if (ds, str(subj), str(ses)) in EXCL or "P1/R" not in sv:
                    continue
                n_sess += 1
                for arm, av in sv.items():
                    if "/" in arm:
                        per[arm].append((av["train_size_mean"], av["test_chars_mean"]))
            for arm, xs in per.items():
                acc[arm].append((sum(x[0] for x in xs) / len(xs), sum(x[1] for x in xs) / len(xs)))
        for arm in sorted(acc, key=lambda a: (a[:2], ["R", "C", "RG", "Rm", "R3", "C3"].index(a[3:]))):
            xs = acc[arm]
            rows.append((ds, len(d["subjects"].get(ds, {})), n_sess, arm,
                         sum(x[0] for x in xs) / len(xs), sum(x[1] for x in xs) / len(xs)))
    return rows
w("\n每臂平均训练集大小、测试折平均试次数（§4；单被试结果文件 train_size_mean、test_chars_mean，会话内→被试内→被试等权；不含 excluded_sessions）：\n")
w("| 数据集 | 被试数 | 会话数 | 管线/臂 | 平均训练集大小（epoch） | 测试折平均试次数 |\n|---|---|---|---|---|---|")
for ds, ns, nse, arm, tr, te in train_test_table():
    w(f"| {ds} | {ns} | {nse} | {arm} | {tr:.1f} | {te:.2f} |")
w("\nR 每折测试覆盖全部试次，C 每折只有约 1/5（登记 §4）；R−C 是相对这一 C 协议的增量，测试折试次组成不同，不能把差全部认定为泄漏。\n")
w("### 4.2 次分析（只报均值与区间，不套判定）\n\n| 项 | 管线 | 数据集 | n | 均值 | 97.5% 区间 |\n|---|---|---|---|---|---|")
for k, name in (("within_char", "字符内 R − C"), ("Rm_minus_RG", "Rm − RG")):
    for p in ("P1", "P2"):
        x = d["secondary"][k][p]
        w(f"| {name} | {p} | 合并（{len(x['n'])} 个） | — | {f(x['mean'])} | {ci(x['ci'])} |")
        for ds, v in x["per_dataset"].items():
            w(f"| {name} | {p} | {ds} | {v['n']} | {f(v['mean'])} | {ci(v['ci'])} |")
w("\n### 4.3 BNCI2014_009 三折敏感性\n\n| 管线 | n | AUC(R3) − AUC(C3) | 97.5% 区间 |\n|---|---|---|---|")
for p in ("P1", "P2"):
    x = d["secondary"]["R3_minus_C3"][p]
    w(f"| {p} | {x['n'].get('BNCI2014_009')} | {f(x['mean'])} | {ci(x['ci'])} |")
w("\n## 5. 时间邻近剔除效应 Rm − RG\n\n依据类别：按事先固定的方案计算，解读探索性。只称「时间邻近剔除效应」；BNCI2015_003 起点间隔 0.078 s、去重叠本身不可行，不在本项解释范围，不外推到这类高密度范式；不与主 Δ 相减做拆分。数值见 4.2。")
rg = d["secondary"]["Rm_minus_RG"]["P1"]["excluded_sessions"]
w(f"该项排除的会话数（按数据集）：{json.dumps(rg, ensure_ascii=False)}。\n")
w("## 6. 偏离披露\n\n见 paper/RESULTS_TEMPLATE.md 第 6 节第 1–13 项原文，以下为本次实际值：")
w("- 第 6 条实际缺项：Lee2019_ERP 被试 12（main）；12-main 未补成（第 14 条：历史尝试次数无法核实，按第 7 条第 3 点停止）。全项目整人去掉 1 人，未触发「> 3 人停机」。")
w("- 第 7/12/13 条：扩内存于 11-10 23:2x UTC+8完成（WSL 18 GB、ar-runner 14 GiB，实测值见 formal/attempts_postrun.tsv 表头）；之后无补跑提交，确认集全部结果产自重建前（d69e50 及更早）。第 13 条判定时点与补跑分支不再适用（第 14 条）。")
w("- 第 14 条：扩内存重建前未留 sha256 清单，以事后多来源记录接受保全缺口（127 个后段 Lee 结果只有 mtime/日志相容证据）。容器 Codex 四轮 + agy 二审 PASS。另：驱动 stderr 每次尝试重开、elapsed_s 从首次尝试起算，据此 d69e50 的 5 项（Lee 25/26/40/44-main、30-null）**疑似有内部重试、待核实**——这只是排查线索，既不证明之前失败，也不能定次数；驱动未逐次记录尝试，无法事后核实。")
w("- 第 8 条校准作业（runner 56efda）与金丝雀作业（b3f454，不碰确认集、内存很轻）并行，偏离校准脚本注释「runner 其余空闲」（该注释是内存考虑；ar-runner 14 GiB）；校准四次 audit.py 均 rc=0、冻结文件核对 OK，未见并行影响校准值的迹象，但未单独验证。")
w("- 第 15 条：汇总输入目录的符号链接桥接（冻结驱动与冻结汇总脚本文件布局不符）；本条文字写于揭盲之后，桥接本身在看分数之前。")
w("- 「未看分数」是执行方声明；可佐证的是第 1–14 条提交时间早于揭盲时间 2026-11-10T20:12:05Z（第 14 条定稿 bci-audit 9c0eae0，校准结果 eaf3ba6）。\n")
rc = json.load(open("results/replication_compare.json")); ra = json.load(open("results/rep_aggregate.json"))
w("## 7. 复现比对（执行方盲态无法确认，DEVIATIONS 第 10 条；本节不称「盲复现」）\n")
w("依据类别：按事先固定的方案（DEVIATIONS 第 8 条，写于任何确认集结果被读之前）。比对脚本 results/compare_replication.py → results/replication_compare.json；复现方汇总 rep_aggregate.py → results/rep_aggregate.json（缺失清单 results/rep_missing.json：Huebner2017 2–6、8 复现缺失；Lee 未抽样 42 人与正式缺失的 12）。\n")
w("- 校准 d = 0.0144 > 0.01 → τ 不可用、「数值一致性未获验证」：被试级只做结构检查（会话集合与每会话 ok/excluded），数值差逐项照报、不用于判通过；类别对照只作描述，不作复现成功的证据。")
rows = rc["rows"]; comp = [x for x in rows if x["compared"]]
orig = sum(x["structure_pass"] is True and x["comparability"] == "原配置" for x in comp)
w(f"- 结构检查：{len(comp)} 名有复现文件的确认集被试会话结构均相同（{sum(x['structure_pass'] is True for x in comp)}/{len(comp)}，字段/身份错误 {sum(bool(x['errors']) for x in comp)} 例）。其中严格原配置 {orig} 人；改后配置 Lee2019_ERP 41、54 已核为可比，Huebner2017 11 可比性未核实，其结构相同仅作记录，不作为可比复现通过的证据。Huebner2017 2、3、4、5、6、8 复现缺失记「未通过（复现缺失）」，不外推。BNCI2015_003 结构计数含 9 人，其中 3–10 两侧均全部会话排除、没有可比数值，只有被试 2 做了数值比对。")
w(f"- Lee 扩样：事先抽样 10 人全部通过结构检查 → 未触发扩样（lee_expansion_triggered = {rc['lee_expansion_triggered']}）。Lee 只抽样复现，结论里不称 Lee 全体已复现。")
w("- 被试级数值差（只报告；正式值取 aggregate.json 被试级、会话等权；复现取 subject_results）：\n")
w("| 数据集 | 有数值的比对被试数 | P1 Δ 最大绝对差 | P2 Δ 最大绝对差 | 单臂 AUC 最大绝对差 |\n|---|---|---|---|---|")
for ds in ["BNCI2014_008", "BNCI2014_009", "BI2013a", "BNCI2015_003", "Huebner2017", "Lee2019_ERP"]:
    xs = [x for x in comp if x["dataset"] == ds and x["numeric"]]
    g = lambda key: max((x["numeric"][key]["abs_diff"] for x in xs if key in x["numeric"]), default=None)
    arm = max((v["abs_diff"] for x in xs for k, v in x["numeric"].items() if not k.endswith("delta")), default=None)
    a = lambda v: "—" if v is None else f"{v:.4f}"
    w(f"| {ds} | {len(xs)} | {a(g('P1/delta'))} | {a(g('P2/delta'))} | {a(arm)} |")
w("\n- 数据集与合并层类别对照（样本构成不同：复现 Huebner2017 6 人、Lee2019_ERP 10 人，正式 12、52 人——**非同一分析集的直接复现**）：\n")
w("纳入人数：正式 BNCI2014_008 7、BNCI2014_009 9、BI2013a 23、Huebner2017 12、Lee2019_ERP 52（缺 12）、BNCI2015_003 1（3–10 全部会话排除）；复现 7、9、23、6（缺 2–6、8）、10（抽样）、1（3–10 全部会话排除）。逐项数值差见 results/replication_compare.json。\n")
w("| 管线 | 层 | 正式 Δ [97.5% 区间] 判定 | 复现 Δ [97.5% 区间] 判定 | 类别相同（描述性） |\n|---|---|---|---|---|")
MAP = {"虚高可忽略": "negligible", "有正向差异，量级未定": "positive_undetermined"}
for pn in ("P1", "P2"):
    fm, rm = d["main"][pn], ra["main"][pn]
    w(f"| {pn} | 合并 | {f(fm['mean'])} {ci(fm['ci'])} {cn(fm['class'])} | {f(rm['pooled']['mean'])} {ci(rm['pooled']['ci975'])} {rm['pooled']['category']} | {'是' if MAP.get(rm['pooled']['category']) == fm['class'] else '否'} |")
    for ds, v in rm["per_dataset"].items():
        fv = fm["per_dataset"][ds]
        w(f"| {pn} | {ds} | {f(fv['mean'])} {ci(fv['ci'])} {cn(fv['class'])} | {f(v['mean'])} {ci(v['ci975'])} {v['category']} | {'是' if MAP.get(v['category']) == fv['class'] else '否'} |")
    so = d["standalone"]["BNCI2015_003"][pn]
    w(f"| {pn} | BNCI2015_003（只单独报告，n=1） | {f(so['mean'])} 无区间／不作判定 | 未进复现合并（有效被试 < 5），无区间／不作判定 | — |")
w(f"\n- 复现方负对照：control_abnormal = {ra['control_abnormal']}。")
w("- 分支 7A 写法：复现在现存的被试上全部通过预设结构检查（数值一致性未获验证；执行方盲态无法确认；Huebner2017 只覆盖 6/12，其中 11 为改后配置；Lee2019_ERP 只抽样 10 人）。表中已生成区间并作出判定的各项类别相同；无区间项不作判定。Huebner2017 11 可比性未核实，且 Huebner2017、Lee2019_ERP 及合并层样本构成不同、数值一致性未验证，只作描述，不据此称确认性结论已获独立复现。差异原因（如 P2 降采样约定）未逐项核对，属候选、原因未定。\n")
w("## 8. 执行方事先预测与实际结果对照\n\n执行方不打分，留给用户或另一家模型。事先预测（PRIOR_ART.md 末节，2026-11-08）：「epoch 随机划分相对按字符分组：单 epoch AUC 虚高 0.01–0.05……依据：领域判断，未核实。」实际合并 Δ：P1 "
  f"{f(d['main']['P1']['mean'])}，P2 {f(d['main']['P2']['mean'])}；字符内 Δ：P1 {f(d['secondary']['within_char']['P1']['mean'])}，P2 {f(d['secondary']['within_char']['P2']['mean'])}；Rm − RG：P1 {f(d['secondary']['Rm_minus_RG']['P1']['mean'])}，P2 {f(d['secondary']['Rm_minus_RG']['P2']['mean'])}。对照判断（第二复核方 agy <run-id> 原文前两句照录；执行方不打分）：「执行方事先预测（0.01–0.05 虚高）显著高估了实际虚高水平。实际等权合并 Δ 仅为 +0.0011（P1）与 +0.0038（P2），均落入 [-0.01, +0.01] 的可忽略区间。」复核方另有两句关于「假设被证伪」与预注册价值的评论，属解读，未录入本页（原文见该报告第 5.1 节第 3 条）。\n")
w("## 9. 依据类别\n\n同模板第 9 节表。另：BI2013a P2 单数据集「量级未定」与 P2 各次分析在部分数据集区间整体 > 0 的观察，凡超出上表的解释，均属看过结果后的分析，不进摘要结论句。\n")
w("## 10. 已删分支与待确认\n\n- 已删分支：1B、1C；2A、2C、2D、2E（两条管线均为 2B）；2F 未触发；3A–3D 机制句按模板默认处理未使用（主判定非 2A）；7B（现存复现结构全部通过、未扩样，未用）。\n- 待确认第 1–3 项未在揭盲前获得外部确认。第 1 项采用模板明确写出的处理，不写机制句；第 2 项适用范围仍未确认，但 BNCI2015_003 无区间、无「有实质虚高」判定，因此不影响本次异质性保护结论；第 3 项 n=1 无法按登记公式计算区间，仅报点估计，不作判定。此处记录实际处理，不将未确认事项追认为已冻结规则。")
Path("paper/RESULTS.md").write_text("\n".join(L) + "\n", encoding="utf-8")
print("ok")
