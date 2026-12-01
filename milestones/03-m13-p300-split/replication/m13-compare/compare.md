> 合成 JSON 演示；不是正式结果。

# M13 逐被试对数

状态：`consistent`。阈值为严格大于；1e-6 是容差一致，不是逐位相等。

预期可能不一致仅表示有已声明的候选解释，不能据此放行或认定实现正确。

## 结构

字符数、试次数、采样率、窗口、run 诊断和平均训练量均核对；结构标量容差 1e-9。逐会话明细及两侧值在 JSON 的 subjects[].structure 中。

| 被试 | 来源 | 会话 | 会话排除 | run 排除 | 字符/试次数 | 闪烁数 | Hz | 窗口秒 |
|---|---|---|---|---|---:|---:|---:|---:|
| BNCI2014_009/2 | formal_main | 0 | False | [] | 6 | 576 | 256.0 | 1.004 |
| BNCI2014_009/2 | formal_main | 1 | False | [] | 6 | 576 | 256.0 | 1.004 |
| BNCI2014_009/2 | formal_null | 0 | False | [] | 6 | 576 | 256.0 | 1.004 |
| BNCI2014_009/2 | formal_null | 1 | False | [] | 6 | 576 | 256.0 | 1.004 |
| BNCI2014_009/2 | independent_main | 0 | False | [] | 6 | 576 | 256.0 | 1.004 |
| BNCI2014_009/2 | independent_main | 1 | False | [] | 6 | 576 | 256.0 | 1.004 |
| BNCI2014_009/2 | independent_null | 0 | False | [] | 6 | 576 | 256.0 | 1.004 |
| BNCI2014_009/2 | independent_null | 1 | False | [] | 6 | 576 | 256.0 | 1.004 |

## 数值绝对差分布

| 指标 | 范围 | n | 绝对差中位数 | 最大值 | 最大值被试 | 超阈值人数 |
|---|---|---:|---:|---:|---|---|
| P1/main/R3_minus_C3 | all | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P1/main/R3_minus_C3 | BNCI2014_009 | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P1/main/R_minus_C | all | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P1/main/R_minus_C | BNCI2014_009 | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P1/main/Rm_minus_RG | all | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P1/main/Rm_minus_RG | BNCI2014_009 | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P1/main/auc/C | all | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P1/main/auc/C | BNCI2014_009 | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P1/main/auc/C3 | all | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P1/main/auc/C3 | BNCI2014_009 | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P1/main/auc/R | all | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P1/main/auc/R | BNCI2014_009 | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P1/main/auc/R3 | all | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P1/main/auc/R3 | BNCI2014_009 | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P1/main/auc/RG | all | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P1/main/auc/RG | BNCI2014_009 | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P1/main/auc/Rm | all | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P1/main/auc/Rm | BNCI2014_009 | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P1/main/within_R_minus_C | all | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P1/main/within_R_minus_C | BNCI2014_009 | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P1/null/R_minus_C | all | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P1/null/R_minus_C | BNCI2014_009 | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P1/null/auc/C | all | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P1/null/auc/C | BNCI2014_009 | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P1/null/auc/R | all | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P1/null/auc/R | BNCI2014_009 | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P2/main/R3_minus_C3 | all | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P2/main/R3_minus_C3 | BNCI2014_009 | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P2/main/R_minus_C | all | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P2/main/R_minus_C | BNCI2014_009 | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P2/main/Rm_minus_RG | all | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P2/main/Rm_minus_RG | BNCI2014_009 | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P2/main/auc/C | all | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P2/main/auc/C | BNCI2014_009 | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P2/main/auc/C3 | all | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P2/main/auc/C3 | BNCI2014_009 | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P2/main/auc/R | all | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P2/main/auc/R | BNCI2014_009 | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P2/main/auc/R3 | all | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P2/main/auc/R3 | BNCI2014_009 | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P2/main/auc/RG | all | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P2/main/auc/RG | BNCI2014_009 | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P2/main/auc/Rm | all | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P2/main/auc/Rm | BNCI2014_009 | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P2/main/within_R_minus_C | all | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P2/main/within_R_minus_C | BNCI2014_009 | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P2/null/R_minus_C | all | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P2/null/R_minus_C | BNCI2014_009 | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P2/null/auc/C | all | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P2/null/auc/C | BNCI2014_009 | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P2/null/auc/R | all | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |
| P2/null/auc/R | BNCI2014_009 | 1 | 0 | 0 | BNCI2014_009/2 | 1e-06: 0, 0.01: 0 |

## 缺失

无。

## 意外不一致

无。

## 预期可能不一致

无。

## 未记录 / 无法比较

- `{"dataset": "BNCI2014_009", "subject": 2, "field": "individual fold train counts", "reason": "formal records mean across folds/seeds only; compared mean, cannot compare individual folds"}`

## 超阈值被试清单

- P1/main/R3_minus_C3 > 1e-06: 无
- P1/main/R3_minus_C3 > 0.01: 无
- P1/main/R_minus_C > 1e-06: 无
- P1/main/R_minus_C > 0.01: 无
- P1/main/Rm_minus_RG > 1e-06: 无
- P1/main/Rm_minus_RG > 0.01: 无
- P1/main/auc/C > 1e-06: 无
- P1/main/auc/C > 0.01: 无
- P1/main/auc/C3 > 1e-06: 无
- P1/main/auc/C3 > 0.01: 无
- P1/main/auc/R > 1e-06: 无
- P1/main/auc/R > 0.01: 无
- P1/main/auc/R3 > 1e-06: 无
- P1/main/auc/R3 > 0.01: 无
- P1/main/auc/RG > 1e-06: 无
- P1/main/auc/RG > 0.01: 无
- P1/main/auc/Rm > 1e-06: 无
- P1/main/auc/Rm > 0.01: 无
- P1/main/within_R_minus_C > 1e-06: 无
- P1/main/within_R_minus_C > 0.01: 无
- P1/null/R_minus_C > 1e-06: 无
- P1/null/R_minus_C > 0.01: 无
- P1/null/auc/C > 1e-06: 无
- P1/null/auc/C > 0.01: 无
- P1/null/auc/R > 1e-06: 无
- P1/null/auc/R > 0.01: 无
- P2/main/R3_minus_C3 > 1e-06: 无
- P2/main/R3_minus_C3 > 0.01: 无
- P2/main/R_minus_C > 1e-06: 无
- P2/main/R_minus_C > 0.01: 无
- P2/main/Rm_minus_RG > 1e-06: 无
- P2/main/Rm_minus_RG > 0.01: 无
- P2/main/auc/C > 1e-06: 无
- P2/main/auc/C > 0.01: 无
- P2/main/auc/C3 > 1e-06: 无
- P2/main/auc/C3 > 0.01: 无
- P2/main/auc/R > 1e-06: 无
- P2/main/auc/R > 0.01: 无
- P2/main/auc/R3 > 1e-06: 无
- P2/main/auc/R3 > 0.01: 无
- P2/main/auc/RG > 1e-06: 无
- P2/main/auc/RG > 0.01: 无
- P2/main/auc/Rm > 1e-06: 无
- P2/main/auc/Rm > 0.01: 无
- P2/main/within_R_minus_C > 1e-06: 无
- P2/main/within_R_minus_C > 0.01: 无
- P2/null/R_minus_C > 1e-06: 无
- P2/null/R_minus_C > 0.01: 无
- P2/null/auc/C > 1e-06: 无
- P2/null/auc/C > 0.01: 无
- P2/null/auc/R > 1e-06: 无
- P2/null/auc/R > 0.01: 无
