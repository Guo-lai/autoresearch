#!/bin/bash
# M13 开发集工程预跑，只跑 Lee2019_ERP（11-08 改为逐会话加载后重跑；前两次无输出失败，推测内存不足）
exec bash ${PROJECT_ROOT}/m13-p300-split/run_devprerun.sh Lee2019_ERP
