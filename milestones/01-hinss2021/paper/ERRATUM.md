# 更正 / Erratum

**中文**：稿件把校准段称为「任务前静息」，并按严格在线、新会话开始前校准的场景来写。之后回查原始录制发现，这段静息采自会话末尾。封存评测的分数不变，但「在新会话开始前用静息校准」这一使用场景的结论不成立，应收窄为：在本数据集的静息段（采自会话末尾）上，分频段静息重定心优于宽带重定心。稿件正文和 PDF 未据此修改。

**English**: The manuscript calls the calibration segment "pre-task rest" and frames the method as strictly online calibration before a new session. A later check of the raw recordings showed the rest segment was recorded at the end of the session. The sealed scores stand, but the deployment claim of calibrating from rest before a new session does not hold; it narrows to: on this dataset's rest segment (recorded at session end), band-wise rest re-centering beats broadband re-centering. The manuscript text and PDF were not revised.

## 编译 / Building

`paper.tex` 引用的样式文件 `paper.sty` 和 `paper.bst` 基于 ICLR 会议模板。两份文件的再分发许可不明，未收录；需要编译时，请从 [ICLR 模板仓库](https://github.com/ICLR/Master-Template) 获取并改名。`paper.bbl` 已包含生成好的参考文献。

The style files `paper.sty` and `paper.bst` referenced by `paper.tex` are based on the ICLR conference template. Their redistribution terms are unclear, so they are not included; to build, fetch them from the [ICLR template repository](https://github.com/ICLR/Master-Template) and rename. `paper.bbl` contains the generated bibliography.
