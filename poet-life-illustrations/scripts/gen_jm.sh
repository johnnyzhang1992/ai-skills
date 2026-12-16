#!/usr/bin/env bash
# 用即梦 CLI 生成一张拼版/单图，下载到指定路径。
# 用法：gen_jm.sh <slug> <page|cover> <ratio 3:2|2:3> <download_path> <prompt_file>
# 提示词写成文件传进来，避免 shell 引号与中文标点出问题。
set -euo pipefail
SLUG="$1"; PAGE="$2"; RATIO="$3"; OUT="$4"; PROMPT_FILE="$5"
MODEL="${JM_MODEL:-seedream_5.0_pro}"
RES="${JM_RES:-1.5K}"

PROMPT="$(cat "$PROMPT_FILE")"
RESP="$(dreamina-canvas node create image \
  --mode t2i --model "$MODEL" --ratio "$RATIO" --resolution "$RES" \
  --prompt "$PROMPT" --title "linbu-$PAGE" \
  --run --wait --timeout 8m --non-interactive --format json)"

RID="$(printf '%s' "$RESP" | python3 -c 'import json,sys; d=json.load(sys.stdin); print(d["data"]["submission"]["resources"][0]["resourceId"])' 2>/dev/null || true)"
if [ -z "$RID" ]; then
  echo "生成失败：$PAGE"
  printf '%s\n' "$RESP" | tail -c 800
  exit 1
fi
dreamina-canvas resource download "$RID" -o "$OUT" --non-interactive >/dev/null
echo "ok $PAGE → $OUT  ($RID)"
