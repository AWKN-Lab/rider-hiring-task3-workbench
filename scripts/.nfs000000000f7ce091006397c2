#!/usr/bin/env bash
# 一条命令跑全部单元测试（AC7：全绿）
set -euo pipefail
cd "$(dirname "$0")/.."
PYTHON="${PYTHON:-python3}"
"$PYTHON" -m pytest tests "$@"
