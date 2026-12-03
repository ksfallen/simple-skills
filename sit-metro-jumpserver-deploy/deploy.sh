#!/bin/bash
# 跳板机部署工具启动脚本
# Git Bash(MSYS) 会把以 / 开头的参数改写成 Windows 路径，`--api "/receipt/xxx"` 会变成
# `C:/Program Files/Git/receipt/xxx`，这里关掉参数转换；相应地脚本路径要先转成 Win 形式，
# 否则原生 python.exe 收到 /d/... 会找不到文件。
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd -W)" || SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
export MSYS_NO_PATHCONV=1
export MSYS2_ARG_CONV_EXCL='*'
python "$SCRIPT_DIR/deploy_jumpserver.py" "$@"
