#!/usr/bin/env bash
# 串行出一批单格图：每格即梦生成 → 下载到 raw/ → 对齐进 panels/
# 用法：gen_batch.sh <page> <idx> [<idx> ...]
set -uo pipefail
cd "$(dirname "$0")/.."
PAGE="$1"; shift
RAW=build/lin-bu/comic/raw; mkdir -p "$RAW"
for IDX in "$@"; do
  PF="build/lin-bu/comic/prompts/${PAGE}_${IDX}.txt"
  [ -f "$PF" ] || { echo "缺 prompt $PF"; continue; }
  SRC="$RAW/${PAGE}_${IDX}.png"
  if [ -s "$SRC" ]; then echo "已有 $PAGE-$IDX，跳过"; else
    if ! bash scripts/gen_jm.sh lin-bu "${PAGE}_${IDX}" 3:2 "$SRC" "$PF" 2>&1 | tail -2; then
      echo "!! $PAGE-$IDX 生成失败，继续下一格"; continue
    fi
  fi
  .venv/bin/python build/lin-bu/tools.py align "$SRC" "$PAGE" "$IDX"
done
