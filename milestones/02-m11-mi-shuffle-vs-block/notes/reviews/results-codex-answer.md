codex
**PASS-WITH-FIXES。** 盲复现全部通过，确认性结局保持 **CSP+LDA：D；TS+LR：B−**。需要修改的是结果页的数字表述和机制解释；目前不能把这份结果表述为“证实打乱不造成乐观偏差”。

未读取项目的 `stats.py`、`make_tables.py`，未联网、写文件或操作看板，未访问禁用数据和目录。本次从保存的逐折分数重算统计，没有重新拟合 EEG 流程，也没有重新执行登记要求的全部原始数据完整性检查。

### 盲复现对照

下表每项都与 `stats.json` **一致到小数点后 4 位**；小 p 值额外保留科学计数法，避免舍入掩盖差异。SD 使用样本 SD，推断单位为 50 名被试，三个家族分别对两流程做 Holm。

| 项目 | CSP+LDA 独立重算 | TS+LR 独立重算 | 与 stats.json |
|---|---:|---:|---|
| n | 50 | 50 | 均一致 |
| AUC Δ 均值 | −0.0010 | −0.0093 | 均一致 |
| AUC Δ SD | 0.0288 | 0.0217 | 均一致 |
| 双侧 t 原始 p | 0.8150015829 | 0.0038519724 | 均一致 |
| TOST 原始 p | 1.153985763e−5 | 0.0005072394 | 均一致 |
| SUP 原始 p | 0.9999976836 | ≈1 | 均一致 |
| 双侧 t Holm p | 0.8150015829 | 0.0077039448 | 均一致 |
| TOST Holm p | 2.307971526e−5 | 0.0005072394 | 均一致 |
| SUP Holm p | 1 | 1 | 均一致 |
| 登记结局 | D | B− | 均一致 |
| BA Δ 均值 | +0.0117 | +0.0146 | 均一致 |
| AUC R−M 均值 | −0.0008 | −0.0039 | 均一致 |
| AUC M−K 均值 | −0.0002 | −0.0054 | 均一致 |
| BA R−M 均值 | +0.0007 | +0.0018 | 均一致 |
| BA M−K 均值 | +0.0110 | +0.0128 | 均一致 |
| N-seg 打乱 AUC 均值 | 0.6294 | 0.7168 | 均一致 |

R、M、K 保存的 AUC/BA 汇总与逐折等权均值的最大差为 **0**。

### 结果页核对与必须修改项

`RESULTS_TABLES.md` 的确认性、描述性及会话分层表，共核对了 **624 个数值字段**，均与 `stats.json` 按展示精度一致；工程标记表也一致。`RESULTS.md` 的主结果表、分解表、BNCI 汇总、相关系数与区间均能对应，以下是例外或解读问题。

所有行号均指向 [RESULTS.md](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/RESULTS.md)。

| 位置 | 问题 | 必须修改为 |
|---|---|---|
| [第 1 行](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/RESULTS.md:1)、[第 7 行](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/RESULTS.md:7)、[第 37 行](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/RESULTS.md:37) | “并不虚高”“没有可察觉的差别”“不是虚高来源”“MOABB 数字不必打折”过宽。TS+LR 存在显著负差；均值等效也不保证每个被试、流程排序或相对真实成绩无偏。 | “在 Lee2019 训练阶段和两条登记流程下，R−K 的总体均值落在登记的 ±0.02 等效范围；CSP+LDA 为 D，TS+LR 为 B−。这不估计两种方法各自相对真实成绩的偏差。” |
| [第 7 行](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/RESULTS.md:7) | “两套 BNCI 重复方向一致”按正负方向不成立：BNCI001 的 TS+LR 为 **+0.0011**。 | “两套 BNCI 描述性均值也接近零，未见一致的正向增量。” |
| [第 16 行](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/RESULTS.md:16) | “两条流程在会话 1、会话 2 方向相同”错误。CSP+LDA 为 **+0.00219955、−0.00411454**；“均在 ±0.004 内”严格说也不成立。 | “TS+LR 两会话均为负；CSP+LDA 两会话异号，约 +0.0022、−0.0041。” |
| [第 38 行](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/RESULTS.md:38)，连带[第 51 行](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/RESULTS.md:51)、[第 68 行](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/RESULTS.md:68) | N-seg 支持特定半块伪标签的可预测性，不能识别“慢漂移明显”，更不能证实“漂移不与类别对齐，于是利用不上”。随机交错不保证有限样本中完全不对齐；相关接近零也不证明机制不存在。 | 保留观察量，改为“与时间相关结构可被流程利用相容；随机交错可能削弱其与真标签的关联，属事后机制假说，本研究未识别该机制及贡献。” |
| [第 38 行](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/RESULTS.md:38) | “风险取决于……而不是漂移本身大不大”把未检验的机制写成排他结论。“理论推导”也未明确标“事后”。 | 改为“类别与时间的耦合可能影响风险；本研究未直接比较区组设计，也未分离漂移幅度等因素。此为事后解释。” |
| [第 38 行](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/RESULTS.md:38) | 被动 BCI “高估 12–30%”未能由本次允许的证据核实；百分比、百分点、指标与参照对象也未交代，不能直接与本研究 AUC 差比较。 | 删除该范围，或补充可核对的原文位置、指标、单位和基线。可以保留“研究设计与估计对象不同，结果不构成直接冲突”的有限对照。 |
| [第 39 行](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/RESULTS.md:39) | “全部来自 M−K，不是分层”数值错误。M−K 占 BA Δ 约 **93.7% / 87.8%**，R−M 并非零。且算术分解不是漂移的因果归因。 | “BA 增量的大部分在 M−K 项；阈值失配是事后假说，未单独检验。”删除或提供依据支持“仍小于常见方法间差距”。 |
| [第 48 行](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/RESULTS.md:48) | “CSP+LDA 略高于区间上沿”错误：**0.629 在 0.55–0.65 内**。 | 删除括号中的这句话。 |
| [第 55 行](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/RESULTS.md:55) | R、M 合计写成 10000 折，遗漏了两流程合计。 | 两流程×两臂合计 **20000 折**；或明确“每流程 R、M 合计 10000 折”。K 合计 1000 折、单类预测 5+4 折正确。 |
| [第 56 行](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/RESULTS.md:56) | 对称性论证基本正确，但“恒等”“不携带信息，只有打乱臂有用”需限定对象和条件。 | 写成“对全部方向配置平均后的分块 AUC，在本设计与标签翻转等变的流程下理论上为 0.5；该平均量因对称性退化，不适合作为此诊断的有效比较量。” |

此外，[第 32 行](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/RESULTS.md:32)“均 ≤0.008”建议改为“绝对均值差最大约 0.00825”。目前写法没有明确绝对值，严格界限也不准确。

事后标注**不完整**：第 39 行阈值解释、第 56 行对称性发现已经明确标注；第 38、51、68 行的机制解释仍应明确标为事后，并改成假说语气。登记内的 Spearman 探索分析本身不属于未登记的事后分析。

### N-seg 对称性判断

**成对抵消论证成立，前提是完整枚举且整条流程对标签翻转等变。**

- 留出块 \(j≥1\)：只翻转该测试块方向，训练标签不变，分数相同；测试标签互补，因此两次 AUC 为 \(a\) 和 \(1-a\)。
- 留出块 0：将其余块方向全部翻转，训练标签整体互补；若流程决策分数随之反号，固定测试标签下两次 AUC 仍互补。
- TS 的特征变换不依赖标签，LR 满足相应对称性。CSP+LDA 还需要考虑 CSP：二分类类别互换使广义特征值变成 \(1-\lambda\)，按 \(|\lambda-0.5|\) 选择滤波器保持相同子空间，再由 LDA 翻转决策方向；数值退化或并列选择属于需保留的实现条件。

实际检查的 100 个 Lee 会话，配置平均后的分块 AUC 与 0.5 的最大差约 **1.11e−16**，符合浮点误差。这里恒为 0.5 的是**配置平均量**，不是每个配置的分块 AUC。BCa 的 NaN 应解释为该退化统计量下区间不可用，不能解释为估计不确定性无限大。

### 建议

保留确认性统计和登记结局，不需要为修正文案重跑。将结果页主结论收窄为“指定数据和流程下，两种 CV 的总体平均 AUC 差实用等效”，并统一替换重复出现的机制断言。被动 BCI 的具体数值对照在补齐可核查来源前应删去；遵照本次禁网要求，我没有验证两篇文献的原文。

### 盲复现代码及原样输出

以下代码通过标准输入执行，未落盘；先按要求进入目录、加载环境，使用 `$PY` 和 `timeout 600`。代码先完成独立计算，最后才加载 `stats.json` 比较。

```bash
cd <PROJECT_ROOT>/m11-a3-shuffle-vs-block/
. ./env.sh
timeout 600 "$PY" - <<'PY'
import json
import numpy as np
from scipy.stats import t
P = ('CSP+LDA', 'TS+LR')
D = {p: [] for p in P}
fold_error = 0.
for subject in range(5, 55):
    x = json.load(open(f'results/lee_s{subject}.json'))
    assert x['subject'] == subject and len(x['sessions']) == 2
    for p in P:
        rows = []
        for s in x['sessions']:
            v = s['pipelines'][p]
            assert (s['n'], s['k']) == (100, 5)
            assert len(v['shuffled']) == len(v['matched']) == 10
            assert len(v['nseg']) == 16
            row = {}
            for metric, keys in [('auc', ('mean','d_strat','d_time')),
                                 ('ba', ('d_ba','d_strat_ba','d_time_ba'))]:
                scores = []
                for arm in ('shuffled','matched','block'):
                    cvs = [v[arm]] if arm == 'block' else v[arm]
                    z = [np.mean([f[metric] for f in c['folds']]) for c in cvs]
                    fold_error = max(fold_error, max(abs(a-c[metric]) for a,c in zip(z,cvs)))
                    scores.append(np.mean(z))
                r,m,k = scores
                row.update(zip(keys, (r-k,r-m,m-k)))
            row['nseg_shuf'] = np.mean([c['shuffled']['auc'] for c in v['nseg']])
            rows.append(row)
        D[p].append({k: np.mean([r[k] for r in rows]) for k in rows[0]})
T = {}
for p in P:
    a = np.array([r['mean'] for r in D[p]])
    n = len(a); m = a.mean(); sd = a.std(ddof=1); se = sd/np.sqrt(n)
    T[p] = dict(n=n, mean=m, sd=sd, p=2*t.sf(abs(m/se),n-1),
                p_tost=max(t.sf((m+.02)/se,n-1),t.cdf((m-.02)/se,n-1)),
                p_sup=t.sf((m-.02)/se,n-1))
for key in ('p','p_tost','p_sup'):
    running = 0.
    for rank,p in enumerate(sorted(P,key=lambda p:T[p][key])):
        running = max(running,min(1.,(2-rank)*T[p][key]))
        T[p][key+'_holm'] = running
invalid = any(q['n']<3 or q['sd']==0 or
              not all(np.isfinite(q[k]) for k in ('p','p_tost','p_sup')) for q in T.values())
for p,q in T.items():
    h,e,u = (q[k]<.05 for k in ('p_holm','p_tost_holm','p_sup_holm'))
    pos = q['mean']>0
    q['outcome'] = ('invalid' if invalid else 'A' if h and pos and u else
                    'B+' if h and pos and e else 'C' if h and pos else
                    'B-' if h and e else 'E' if h else 'D' if e else 'F')
# Reference loaded only after independent computation.
S = json.load(open('stats.json'))
print('metric | CSP+LDA: independent / reference | TS+LR: independent / reference | match_4dp')
for key in T[P[0]]:
    cells=[]; ok=[]
    for p in P:
        a=T[p][key]; b=S['confirmatory']['tests'][p][key]
        if key=='outcome':
            b=b.split()[0]; cells.append(f'{a} / {b}'); ok.append(a==b)
        else:
            cells.append(f'{a:.10g} / {b:.10g}'); ok.append(f'{a:.4f}'==f'{b:.4f}')
    print(key+' | '+' | '.join(cells)+' | '+str(ok))
for key in ('d_ba','d_strat','d_time','d_strat_ba','d_time_ba','nseg_shuf'):
    cells=[]; ok=[]
    for p in P:
        a=np.mean([r[key] for r in D[p]]); b=S['lee_descriptive'][p][key]['mean']
        cells.append(f'{a:.10g} / {b:.10g}'); ok.append(f'{a:.4f}'==f'{b:.4f}')
    print(key+' | '+' | '.join(cells)+' | '+str(ok))
print(f'max_fold_summary_error={fold_error:.3g}')
PY
```

原样标准输出，退出码 0：

```text
metric | CSP+LDA: independent / reference | TS+LR: independent / reference | match_4dp
n | 50 / 50 | 50 / 50 | [True, True]
mean | -0.000957496115 / -0.000957496115 | -0.009293388556 / -0.009293388556 | [True, True]
sd | 0.02878113239 / 0.02878113239 | 0.02165758877 / 0.02165758877 | [True, True]
p | 0.8150015829 / 0.8150015829 | 0.003851972406 / 0.003851972406 | [True, True]
p_tost | 1.153985763e-05 / 1.153985763e-05 | 0.0005072394149 / 0.0005072394149 | [True, True]
p_sup | 0.9999976836 / 0.9999976836 | 1 / 1 | [True, True]
p_holm | 0.8150015829 / 0.8150015829 | 0.007703944811 / 0.007703944811 | [True, True]
p_tost_holm | 2.307971526e-05 / 2.307971526e-05 | 0.0005072394149 / 0.0005072394149 | [True, True]
p_sup_holm | 1 / 1 | 1 / 1 | [True, True]
outcome | D / D | B- / B- | [True, True]
d_ba | 0.01171031358 / 0.01171031358 | 0.01460709457 / 0.01460709457 | [True, True]
d_strat | -0.0007570954878 / -0.0007570954878 | -0.003911660284 / -0.003911660284 | [True, True]
d_time | -0.0002004006272 / -0.0002004006272 | -0.005381728272 / -0.005381728272 | [True, True]
d_strat_ba | 0.0007393337218 / 0.0007393337218 | 0.001780704018 / 0.001780704018 | [True, True]
d_time_ba | 0.01097097985 / 0.01097097985 | 0.01282639055 / 0.01282639055 | [True, True]
nseg_shuf | 0.62937 / 0.62937 | 0.7167775 / 0.7167775 | [True, True]
max_fold_summary_error=0
```
tokens used
62,250
**PASS-WITH-FIXES。** 盲复现全部通过，确认性结局保持 **CSP+LDA：D；TS+LR：B−**。需要修改的是结果页的数字表述和机制解释；目前不能把这份结果表述为“证实打乱不造成乐观偏差”。

未读取项目的 `stats.py`、`make_tables.py`，未联网、写文件或操作看板，未访问禁用数据和目录。本次从保存的逐折分数重算统计，没有重新拟合 EEG 流程，也没有重新执行登记要求的全部原始数据完整性检查。

### 盲复现对照

下表每项都与 `stats.json` **一致到小数点后 4 位**；小 p 值额外保留科学计数法，避免舍入掩盖差异。SD 使用样本 SD，推断单位为 50 名被试，三个家族分别对两流程做 Holm。

| 项目 | CSP+LDA 独立重算 | TS+LR 独立重算 | 与 stats.json |
|---|---:|---:|---|
| n | 50 | 50 | 均一致 |
| AUC Δ 均值 | −0.0010 | −0.0093 | 均一致 |
| AUC Δ SD | 0.0288 | 0.0217 | 均一致 |
| 双侧 t 原始 p | 0.8150015829 | 0.0038519724 | 均一致 |
| TOST 原始 p | 1.153985763e−5 | 0.0005072394 | 均一致 |
| SUP 原始 p | 0.9999976836 | ≈1 | 均一致 |
| 双侧 t Holm p | 0.8150015829 | 0.0077039448 | 均一致 |
| TOST Holm p | 2.307971526e−5 | 0.0005072394 | 均一致 |
| SUP Holm p | 1 | 1 | 均一致 |
| 登记结局 | D | B− | 均一致 |
| BA Δ 均值 | +0.0117 | +0.0146 | 均一致 |
| AUC R−M 均值 | −0.0008 | −0.0039 | 均一致 |
| AUC M−K 均值 | −0.0002 | −0.0054 | 均一致 |
| BA R−M 均值 | +0.0007 | +0.0018 | 均一致 |
| BA M−K 均值 | +0.0110 | +0.0128 | 均一致 |
| N-seg 打乱 AUC 均值 | 0.6294 | 0.7168 | 均一致 |

R、M、K 保存的 AUC/BA 汇总与逐折等权均值的最大差为 **0**。

### 结果页核对与必须修改项

`RESULTS_TABLES.md` 的确认性、描述性及会话分层表，共核对了 **624 个数值字段**，均与 `stats.json` 按展示精度一致；工程标记表也一致。`RESULTS.md` 的主结果表、分解表、BNCI 汇总、相关系数与区间均能对应，以下是例外或解读问题。

所有行号均指向 [RESULTS.md](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/RESULTS.md)。

| 位置 | 问题 | 必须修改为 |
|---|---|---|
| [第 1 行](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/RESULTS.md:1)、[第 7 行](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/RESULTS.md:7)、[第 37 行](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/RESULTS.md:37) | “并不虚高”“没有可察觉的差别”“不是虚高来源”“MOABB 数字不必打折”过宽。TS+LR 存在显著负差；均值等效也不保证每个被试、流程排序或相对真实成绩无偏。 | “在 Lee2019 训练阶段和两条登记流程下，R−K 的总体均值落在登记的 ±0.02 等效范围；CSP+LDA 为 D，TS+LR 为 B−。这不估计两种方法各自相对真实成绩的偏差。” |
| [第 7 行](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/RESULTS.md:7) | “两套 BNCI 重复方向一致”按正负方向不成立：BNCI001 的 TS+LR 为 **+0.0011**。 | “两套 BNCI 描述性均值也接近零，未见一致的正向增量。” |
| [第 16 行](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/RESULTS.md:16) | “两条流程在会话 1、会话 2 方向相同”错误。CSP+LDA 为 **+0.00219955、−0.00411454**；“均在 ±0.004 内”严格说也不成立。 | “TS+LR 两会话均为负；CSP+LDA 两会话异号，约 +0.0022、−0.0041。” |
| [第 38 行](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/RESULTS.md:38)，连带[第 51 行](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/RESULTS.md:51)、[第 68 行](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/RESULTS.md:68) | N-seg 支持特定半块伪标签的可预测性，不能识别“慢漂移明显”，更不能证实“漂移不与类别对齐，于是利用不上”。随机交错不保证有限样本中完全不对齐；相关接近零也不证明机制不存在。 | 保留观察量，改为“与时间相关结构可被流程利用相容；随机交错可能削弱其与真标签的关联，属事后机制假说，本研究未识别该机制及贡献。” |
| [第 38 行](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/RESULTS.md:38) | “风险取决于……而不是漂移本身大不大”把未检验的机制写成排他结论。“理论推导”也未明确标“事后”。 | 改为“类别与时间的耦合可能影响风险；本研究未直接比较区组设计，也未分离漂移幅度等因素。此为事后解释。” |
| [第 38 行](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/RESULTS.md:38) | 被动 BCI “高估 12–30%”未能由本次允许的证据核实；百分比、百分点、指标与参照对象也未交代，不能直接与本研究 AUC 差比较。 | 删除该范围，或补充可核对的原文位置、指标、单位和基线。可以保留“研究设计与估计对象不同，结果不构成直接冲突”的有限对照。 |
| [第 39 行](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/RESULTS.md:39) | “全部来自 M−K，不是分层”数值错误。M−K 占 BA Δ 约 **93.7% / 87.8%**，R−M 并非零。且算术分解不是漂移的因果归因。 | “BA 增量的大部分在 M−K 项；阈值失配是事后假说，未单独检验。”删除或提供依据支持“仍小于常见方法间差距”。 |
| [第 48 行](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/RESULTS.md:48) | “CSP+LDA 略高于区间上沿”错误：**0.629 在 0.55–0.65 内**。 | 删除括号中的这句话。 |
| [第 55 行](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/RESULTS.md:55) | R、M 合计写成 10000 折，遗漏了两流程合计。 | 两流程×两臂合计 **20000 折**；或明确“每流程 R、M 合计 10000 折”。K 合计 1000 折、单类预测 5+4 折正确。 |
| [第 56 行](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/RESULTS.md:56) | 对称性论证基本正确，但“恒等”“不携带信息，只有打乱臂有用”需限定对象和条件。 | 写成“对全部方向配置平均后的分块 AUC，在本设计与标签翻转等变的流程下理论上为 0.5；该平均量因对称性退化，不适合作为此诊断的有效比较量。” |

此外，[第 32 行](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/RESULTS.md:32)“均 ≤0.008”建议改为“绝对均值差最大约 0.00825”。目前写法没有明确绝对值，严格界限也不准确。

事后标注**不完整**：第 39 行阈值解释、第 56 行对称性发现已经明确标注；第 38、51、68 行的机制解释仍应明确标为事后，并改成假说语气。登记内的 Spearman 探索分析本身不属于未登记的事后分析。

### N-seg 对称性判断

**成对抵消论证成立，前提是完整枚举且整条流程对标签翻转等变。**

- 留出块 \(j≥1\)：只翻转该测试块方向，训练标签不变，分数相同；测试标签互补，因此两次 AUC 为 \(a\) 和 \(1-a\)。
- 留出块 0：将其余块方向全部翻转，训练标签整体互补；若流程决策分数随之反号，固定测试标签下两次 AUC 仍互补。
- TS 的特征变换不依赖标签，LR 满足相应对称性。CSP+LDA 还需要考虑 CSP：二分类类别互换使广义特征值变成 \(1-\lambda\)，按 \(|\lambda-0.5|\) 选择滤波器保持相同子空间，再由 LDA 翻转决策方向；数值退化或并列选择属于需保留的实现条件。

实际检查的 100 个 Lee 会话，配置平均后的分块 AUC 与 0.5 的最大差约 **1.11e−16**，符合浮点误差。这里恒为 0.5 的是**配置平均量**，不是每个配置的分块 AUC。BCa 的 NaN 应解释为该退化统计量下区间不可用，不能解释为估计不确定性无限大。

### 建议

保留确认性统计和登记结局，不需要为修正文案重跑。将结果页主结论收窄为“指定数据和流程下，两种 CV 的总体平均 AUC 差实用等效”，并统一替换重复出现的机制断言。被动 BCI 的具体数值对照在补齐可核查来源前应删去；遵照本次禁网要求，我没有验证两篇文献的原文。

### 盲复现代码及原样输出

以下代码通过标准输入执行，未落盘；先按要求进入目录、加载环境，使用 `$PY` 和 `timeout 600`。代码先完成独立计算，最后才加载 `stats.json` 比较。

```bash
cd <PROJECT_ROOT>/m11-a3-shuffle-vs-block/
. ./env.sh
timeout 600 "$PY" - <<'PY'
import json
import numpy as np
from scipy.stats import t
P = ('CSP+LDA', 'TS+LR')
D = {p: [] for p in P}
fold_error = 0.
for subject in range(5, 55):
    x = json.load(open(f'results/lee_s{subject}.json'))
    assert x['subject'] == subject and len(x['sessions']) == 2
    for p in P:
        rows = []
        for s in x['sessions']:
            v = s['pipelines'][p]
            assert (s['n'], s['k']) == (100, 5)
            assert len(v['shuffled']) == len(v['matched']) == 10
            assert len(v['nseg']) == 16
            row = {}
            for metric, keys in [('auc', ('mean','d_strat','d_time')),
                                 ('ba', ('d_ba','d_strat_ba','d_time_ba'))]:
                scores = []
                for arm in ('shuffled','matched','block'):
                    cvs = [v[arm]] if arm == 'block' else v[arm]
                    z = [np.mean([f[metric] for f in c['folds']]) for c in cvs]
                    fold_error = max(fold_error, max(abs(a-c[metric]) for a,c in zip(z,cvs)))
                    scores.append(np.mean(z))
                r,m,k = scores
                row.update(zip(keys, (r-k,r-m,m-k)))
            row['nseg_shuf'] = np.mean([c['shuffled']['auc'] for c in v['nseg']])
            rows.append(row)
        D[p].append({k: np.mean([r[k] for r in rows]) for k in rows[0]})
T = {}
for p in P:
    a = np.array([r['mean'] for r in D[p]])
    n = len(a); m = a.mean(); sd = a.std(ddof=1); se = sd/np.sqrt(n)
    T[p] = dict(n=n, mean=m, sd=sd, p=2*t.sf(abs(m/se),n-1),
                p_tost=max(t.sf((m+.02)/se,n-1),t.cdf((m-.02)/se,n-1)),
                p_sup=t.sf((m-.02)/se,n-1))
for key in ('p','p_tost','p_sup'):
    running = 0.
    for rank,p in enumerate(sorted(P,key=lambda p:T[p][key])):
        running = max(running,min(1.,(2-rank)*T[p][key]))
        T[p][key+'_holm'] = running
invalid = any(q['n']<3 or q['sd']==0 or
              not all(np.isfinite(q[k]) for k in ('p','p_tost','p_sup')) for q in T.values())
for p,q in T.items():
    h,e,u = (q[k]<.05 for k in ('p_holm','p_tost_holm','p_sup_holm'))
    pos = q['mean']>0
    q['outcome'] = ('invalid' if invalid else 'A' if h and pos and u else
                    'B+' if h and pos and e else 'C' if h and pos else
                    'B-' if h and e else 'E' if h else 'D' if e else 'F')
# Reference loaded only after independent computation.
S = json.load(open('stats.json'))
print('metric | CSP+LDA: independent / reference | TS+LR: independent / reference | match_4dp')
for key in T[P[0]]:
    cells=[]; ok=[]
    for p in P:
        a=T[p][key]; b=S['confirmatory']['tests'][p][key]
        if key=='outcome':
            b=b.split()[0]; cells.append(f'{a} / {b}'); ok.append(a==b)
        else:
            cells.append(f'{a:.10g} / {b:.10g}'); ok.append(f'{a:.4f}'==f'{b:.4f}')
    print(key+' | '+' | '.join(cells)+' | '+str(ok))
for key in ('d_ba','d_strat','d_time','d_strat_ba','d_time_ba','nseg_shuf'):
    cells=[]; ok=[]
    for p in P:
        a=np.mean([r[key] for r in D[p]]); b=S['lee_descriptive'][p][key]['mean']
        cells.append(f'{a:.10g} / {b:.10g}'); ok.append(f'{a:.4f}'==f'{b:.4f}')
    print(key+' | '+' | '.join(cells)+' | '+str(ok))
print(f'max_fold_summary_error={fold_error:.3g}')
PY
```

原样标准输出，退出码 0：

```text
metric | CSP+LDA: independent / reference | TS+LR: independent / reference | match_4dp
n | 50 / 50 | 50 / 50 | [True, True]
mean | -0.000957496115 / -0.000957496115 | -0.009293388556 / -0.009293388556 | [True, True]
sd | 0.02878113239 / 0.02878113239 | 0.02165758877 / 0.02165758877 | [True, True]
p | 0.8150015829 / 0.8150015829 | 0.003851972406 / 0.003851972406 | [True, True]
p_tost | 1.153985763e-05 / 1.153985763e-05 | 0.0005072394149 / 0.0005072394149 | [True, True]
p_sup | 0.9999976836 / 0.9999976836 | 1 / 1 | [True, True]
p_holm | 0.8150015829 / 0.8150015829 | 0.007703944811 / 0.007703944811 | [True, True]
p_tost_holm | 2.307971526e-05 / 2.307971526e-05 | 0.0005072394149 / 0.0005072394149 | [True, True]
p_sup_holm | 1 / 1 | 1 / 1 | [True, True]
outcome | D / D | B- / B- | [True, True]
d_ba | 0.01171031358 / 0.01171031358 | 0.01460709457 / 0.01460709457 | [True, True]
d_strat | -0.0007570954878 / -0.0007570954878 | -0.003911660284 / -0.003911660284 | [True, True]
d_time | -0.0002004006272 / -0.0002004006272 | -0.005381728272 / -0.005381728272 | [True, True]
d_strat_ba | 0.0007393337218 / 0.0007393337218 | 0.001780704018 / 0.001780704018 | [True, True]
d_time_ba | 0.01097097985 / 0.01097097985 | 0.01282639055 / 0.01282639055 | [True, True]
nseg_shuf | 0.62937 / 0.62937 | 0.7167775 / 0.7167775 | [True, True]
max_fold_summary_error=0
```
