"""出图预算表 + 拼版 prompt 的场景素材。

用法：
    .venv/bin/python -m scripts.plan_images build/<slug>/comic/pages.yaml
    .venv/bin/python -m scripts.plan_images <pages.yaml> --emit /tmp/sheets.md

只做统计与文本拼装，不生成图片、不改数据。输出：
1. 两种出图模式的张数对比（单格 / 拼版）；
2. 每页四格场景，按左上→右上→左下→右下排好，供拼版 prompt 直接用；
3. 高风险格与「同页四格太像」预警 —— 这两类最容易让拼版串场或返工。
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

from scripts.lib import load_timeline

RISK = [
    ("静物/无人", r"画面里没有人|空无一人|不要画人|室内空无一人|院里空无一人|没有人"),
    ("空纸/空碑", r"(纸|卷|册|书|碑|名牌|笺|稿|版位).{0,8}完全空白|完全空白.{0,8}(纸|卷|册|书|碑)|不刻一字|没有任何笔画|不要有任何墨线"),
    ("女性角色", r"妇人|女子|少女|老妇|母亲|婢|姬|新嫁娘|宫女"),
    ("少年/孩童", r"少年|孩童|童子|小童|幼儿|七八岁|(?<![一二三四五六七八九])十岁"),
    ("群像多人", r"十人|十名|五名|四名|六七个|众人|人群|围着"),
]

INDOOR = r"屋内|室内|案侧|案后|书斋|厅堂"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="出图预算与拼版场景素材")
    ap.add_argument("spec", help="pages.yaml")
    ap.add_argument("--emit", default=None, help="把每页场景段另存为 Markdown")
    args = ap.parse_args(argv)

    data = load_timeline(Path(args.spec))
    pages = data["pages"]
    four = [p for p in pages if p.get("layout") != "works"]
    works = [p for p in pages if p.get("layout") == "works"]

    panels = sum(len(p.get("panels", [])) for p in four)
    single = panels + 1  # 每格一张 + 封面
    sheet = len(four) + 1  # 每页一张拼版 + 封面

    print(f"页数 {len(pages)}（四格页 {len(four)} / 清单页 {len(works)}），四格共 {panels} 格")
    print(f"  模式 A 单格出图：{panels} 格 + 1 封面 = {single} 张")
    print(f"  模式 B 拼版出图：{len(four)} 页 + 1 封面 = {sheet} 张  "
          f"（省 {single - sheet} 张，-{round((single - sheet) / single * 100)}%）")
    if works:
        print(f"  清单页 {len(works)} 页的 {sum(len(w.get('frames') or []) for w in works)} 帧横带复用正文页图，不新出")

    lines: list[str] = ["# 拼版场景段（左上 / 右上 / 左下 / 右下）", ""]
    for p in four:
        pid, title = p["id"], p.get("title", "")
        scenes = [x.get("scene", "") for x in p.get("panels", [])]
        print(f"\n[{pid}] {title}")
        lines.append(f"## {pid} · {title}")
        lines.append("")
        for label, s in zip(("左上格", "右上格", "左下格", "右下格"), scenes):
            print(f"  {label}: {s[:58]}{'…' if len(s) > 58 else ''}")
            lines.append(f"- **{label}**：{s}")
        lines.append("")

        risks: list[str] = []
        for i, s in enumerate(scenes, 1):
            hits = [name for name, pat in RISK if re.search(pat, s)]
            if hits:
                risks.append(f"第 {i} 格 {'/'.join(hits)}")
        if risks:
            print("  ⚠ " + "；".join(risks))
            lines.append("> ⚠ " + "；".join(risks))
            lines.append("")

        indoor = sum(bool(re.search(INDOOR, s)) for s in scenes)
        if indoor >= 3:
            msg = f"同页 {indoor} 格都是室内/案前，拼版容易串场 —— 建议这页回退模式 A"
            print(f"  ⚠ {msg}")
            lines.append(f"> ⚠ {msg}")
            lines.append("")

    if args.emit:
        out = Path(args.emit)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text("\n".join(lines), encoding="utf-8")
        print(f"\n场景段已写入 {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
