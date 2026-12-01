状态：DONE
最后更新时间（UTC）：2026-11-10T20:22:03.944903+00:00
已完成的步骤：读取续单状态和既有调用记录；启动前与收尾后冻结22/22及FROZEN登记自身sha256一致；四会话各2次共8次FunctionCall.get(timeout=0)取原始Traceback，逐次写errors_missing.json；固定输入下确定性错误均不重试；云端160个已写出结果与本地文件集合、原调用sha256一一对应，本地全部逐文件复核；1320条输入清单路径唯一齐全且哈希未变；应用已停、Volume已删；末次月账单已查。
工程续单已完成；正式结果仍160/165，未生成或伪造5个缺失会话文件。

被试完成情况（仅工程状态，沿用前单状态）：
|被试|ses-01|ses-02|ses-03|
|---|---|---|---|
|sub-006|done|done|done|
|sub-009|done|done|done|
|sub-010|done|done|done|
|sub-013|done|done|excluded|
|sub-015|done|done|done|
|sub-017|done|done|done|
|sub-019|done|done|done|
|sub-020|done|done|done|
|sub-021|done|done|done|
|sub-023|done|done|未完成（确定性错误）|
|sub-024|done|done|done|
|sub-026|done|done|done|
|sub-027|done|done|done|
|sub-028|done|done|done|
|sub-030|done|done|done|
|sub-031|done|done|done|
|sub-033|done|done|done|
|sub-038|done|done|done|
|sub-039|done|done|done|
|sub-040|done|done|done|
|sub-042|done|done|done|
|sub-043|done|done|done|
|sub-045|done|done|done|
|sub-047|done|done|done|
|sub-048|done|done|done|
|sub-049|done|done|done|
|sub-050|done|未完成（确定性错误）|未完成（确定性错误）|
|sub-052|done|done|done|
|sub-053|done|done|done|
|sub-055|done|done|done|
|sub-056|done|done|done|
|sub-057|done|done|done|
|sub-058|done|未完成（确定性错误）|done|
|sub-060|done|done|done|
|sub-061|done|done|done|
|sub-063|done|done|done|
|sub-064|done|done|done|
|sub-065|done|done|done|
|sub-066|done|done|done|
|sub-067|done|done|done|
|sub-070|done|done|done|
|sub-071|done|done|done|
|sub-072|done|done|未完成（确定性错误）|
|sub-073|done|done|done|
|sub-075|done|done|done|
|sub-076|done|done|done|
|sub-078|done|done|done|
|sub-079|done|done|done|
|sub-082|done|done|done|
|sub-083|done|done|done|
|sub-084|done|done|done|
|sub-086|done|done|done|
|sub-087|done|done|done|
|sub-088|done|done|done|
|sub-090|done|done|done|

未完成会话对象：sub-023/ses-03、sub-050/ses-03均ValueError（64行通道集合）；sub-050/ses-02、sub-058/ses-02均AttributeError（MNE读取时ndarray无get）；每会话已有2次相同Traceback，本单均不重试。sub-072/ses-03按用户指令不再重试，沿用其3次确定性通道错误。
产物路径与sha256：<PROJECT_ROOT>/m15-load-vs-drift/modal/errors_missing.json sha256 66e23119bd86779dd24cb439ee937f0f85789ea07981efcd00ea8a377ecfc39d；全部160个结果逐文件SHA256在modal/continuation-verification.json；新取回结果0，新结果SHA256无；输入清单sha256 516ef05037c81613ff7c77fbf627a7cad32a8259b4014acaef718353b795cb70。
外部资源状态：应用m15-<run-id>（ap-<redacted>）已stop，平台列表state=stopped、tasks=0，历史记录保留（app_deleted=false、app_stopped=true）；Volume m15-ds003523 已delete，末次volume list无该项；本月Modal CLI累计 4.89377666 美元（可能计费延迟），查询UTC 2026-11-10T20:20:52.740047+00:00。本单未部署/未下载数据/未提交新调用；调用号仍见modal_calls.json，attempts.tsv与调用表字节未变。
取错调用编号：fc-<redacted>, fc-<redacted>, fc-<redacted>, fc-<redacted>, fc-<redacted>, fc-<redacted>, fc-<redacted>, fc-<redacted>。
当前核验证据：modal/continuation-verification.json、modal/continuation-cloud-inventory.json、modal/cleanup.json、modal/continuation-billing-final.json；原176的final-check.json、external-final.json、ARTIFACTS.sha256是历史快照，本续单用continuation-ARTIFACTS.sha256。
辅助层修复：初次WSL复合命令引号解析失败，改参数化临时脚本后成功；探测<HOST_REPO>/.venv发现无modal，使用前单同一anaconda Python、Modal 1.6.1；未改环境或冻结文件。
下一步从哪接：Docker Claude 读modal/errors_missing.json和交付报告；本单无等待作业、无遗留云端资源、无待执行重试。研究判断由用户/Docker Claude处理。
工作目录：<RUNS_DIR>/<run-id>/work
卡点：无（工程续单）；五会话未完成状态与报错已明确交接。
