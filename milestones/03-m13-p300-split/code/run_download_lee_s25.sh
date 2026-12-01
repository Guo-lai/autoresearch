#!/bin/bash
# M13：补下 Lee2019_ERP 被试 25（主下载任务 11-08 13:53Z 三次重试均失败）；submit.sh 不传脚本参数，故单独包一层
exec bash ${PROJECT_ROOT}/m13-p300-split/run_download_lee.sh 25 25
