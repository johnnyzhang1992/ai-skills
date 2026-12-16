#!/usr/bin/env bash
# 把 git 正本同步到 WorkBuddy 的技能目录。
#
# ★ 方向固定：~/ai-skills（git 正本） → ~/.workbuddy/skills（接收方）
#   WorkBuddy 那份不是来源，只是副本。任何技能改动都先改 git，再跑本脚本，
#   绝不在 ~/.workbuddy/skills 里直接编辑——那样改完既没版本控制，
#   下次同步还会被盖掉。
#
# 为什么这个技能是实体目录而不是软链（其他几个都是软链）：
#   ~/.workbuddy/skills/poet-life-illustrations/build/ 有约 3 GB 生成产物，
#   不在 git 里。.gitignore 挡着它，转软链会让这批产物从路径上消失。
#   所以它保持实体目录，靠本脚本对齐。
#
# 用法：
#   ./sync-workbuddy.sh            正向同步 git → workbuddy（不带 --delete）
#   ./sync-workbuddy.sh --check    只看差异
#   ./sync-workbuddy.sh --rescue   反向：把 workbuddy 独有的内容捞回 git
#                                  （只在确认正本被改坏时用，用完立刻改回正向）
set -euo pipefail

WB="$HOME/.workbuddy/skills/poet-life-illustrations"
GIT="$HOME/ai-skills/poet-life-illustrations"

EX=(--exclude=.git --exclude=.venv --exclude=build --exclude=__pycache__/
    --exclude='*.pyc' --exclude=.pytest_cache --exclude=.DS_Store
    --exclude='examples/*/images/' --exclude='examples/*/prompts/'
    --exclude='examples/*/article.md' --exclude='examples/*/preview.html'
    --exclude='examples/*/wechat.html' --exclude='examples/*/qc-report.md'
    --exclude='examples/*/face-contact-sheet.png')

case "${1:-}" in
  --check)
    d=$(diff -rq "${EX[@]}" "$WB" "$GIT" 2>/dev/null || true)
    if [ -z "$d" ]; then echo "  ✓ 两边一致"; else
      echo "$d" | sed 's/^/  /'
      echo
      echo "  说明：Only in ai-skills 的行是 git 独有（README/docs/本脚本），正常。"
      echo "        Only in .workbuddy 的行若不是 build，就是有人在副本里改了东西——"
      echo "        先用 --rescue 捞回正本，别直接同步覆盖掉。"
    fi
    echo
    echo "  SKILL.md  git $(wc -l < "$GIT/SKILL.md" | tr -d ' ') 行 / workbuddy $(wc -l < "$WB/SKILL.md" | tr -d ' ') 行"
    echo "  examples  git $(ls "$GIT/examples" 2>/dev/null | wc -l | tr -d ' ') 套 / workbuddy $(ls "$WB/examples" 2>/dev/null | wc -l | tr -d ' ') 套"
    ;;
  --rescue)
    echo "  ⚠ 反向：workbuddy → git。只用于正本被改坏的抢救。"
    rsync -a "${EX[@]}" "$WB/" "$GIT/"
    echo "  完成。请立刻 git add / commit / push，然后改回正向。"
    ;;
  *)
    rsync -a "${EX[@]}" "$GIT/" "$WB/"
    echo "  ✓ git → workbuddy 同步完成"
    echo "  校验：$(diff -rq "${EX[@]}" "$GIT" "$WB" 2>/dev/null | grep -c 'Only in /Users/johnnyzhang/.workbuddy' || true) 处 workbuddy 独有内容"
    ;;
esac
