#!/usr/bin/env python3
"""storyboard.yaml → 竖屏成片。**骨架：时间轴可用，渲染未实现。**

已实现且经过验证的只有 `compute_timeline()` —— 时间轴数学。它在《冬晚对雪忆胡居士家》
的 build.sh 上反推验证过（segs=[3.5,4.87,4.58,4.65,4.61]、trans=0.3 → 切点
3.35/7.92/12.2/16.55、总长 21.01，与成片完全吻合）。

渲染部分等 `references/open-questions.md` 里三块定完再写：画幅决定缩放链，
字幕决定叠层方式，配音决定段时长来源。现在写会把参数钉死在错误的假设上。
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

try:
    import yaml
except ImportError:  # pragma: no cover
    sys.exit("需要 PyYAML：pip install PyYAML")


# ---------- 已定：时间轴数学 ----------

def compute_timeline(visible, trans):
    """每镜「完整可见时长」+ 溶解时长 → 段长、xfade offset、可见边界、总长。

    xfade 的性质：输出总长 = offset + 后一段时长，前一段超出 offset 的尾巴被丢掉。
    要让第 k 镜正好完整可见 v_k 秒，段长必须比可见时长多出一截去喂溶解重叠：

        segs[0]     = v_0 + trans/2
        segs[k]     = v_k + trans          (0 < k < n-1)
        segs[n-1]   = v_{n-1}              (末段不再加，靠 trim 收)

    由此 offset_0 = segs[0] - trans = v_0 - trans/2，即溶解**中点**落在 v_0 上——
    这正是字幕换点该在的位置：字翻过去的瞬间，画面刚好换完一半。
    """
    n = len(visible)
    if n == 0:
        return {"segs": [], "offsets": [], "bounds": [0.0], "total": 0.0}
    if n == 1:
        return {"segs": [round(visible[0], 3)], "offsets": [],
                "bounds": [0.0, round(visible[0], 3)], "total": round(visible[0], 3)}

    segs = [visible[0] + trans / 2]
    segs += [v + trans for v in visible[1:n - 1]]
    segs.append(visible[n - 1])
    segs = [round(s, 3) for s in segs]

    offsets, cum = [], segs[0]
    for k in range(1, n):
        off = round(cum - trans, 3)
        offsets.append(off)
        cum = off + segs[k]

    bounds = [0.0] + [round(o + trans / 2, 3) for o in offsets]
    total = round(offsets[-1] + segs[-1], 3)
    bounds.append(total)
    return {"segs": segs, "offsets": offsets, "bounds": bounds, "total": total}


def probe(path):
    """ffprobe 取真实时长。旁白一旦生成，段时长必须以它为准，不用估算。"""
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", path], capture_output=True, text=True)
    return round(float(r.stdout.strip()), 3)


def items(story):
    """标题屏 + 正文镜 + 收束屏，归一成同一种条目。成片是这三段拼起来的，
    只算 shots 会把头尾两屏丢掉。"""
    out = []
    if story.get("title"):
        t = dict(story["title"]); t.setdefault("id", "title"); t.setdefault("card", True)
        out.append(t)
    out += [dict(s) for s in story.get("shots", [])]
    if story.get("end"):
        e = dict(story["end"]); e.setdefault("id", "end"); e.setdefault("card", True)
        out.append(e)
    return out


def visible_from(story, lead=0.30, tail=0.55, blank=5.0):
    """每镜完整可见时长。

    优先级：实测音频 > 显式 hold > 按旁白字数估 > 空白占位（流程是画面→稿→音，
    分镜刚生出来时 narration 就是空的，此时不能用字数估，否则算出 1 秒多的假排期）。
    """
    out = []
    for item in items(story):
        audio = os.path.join(story.get("_narr_dir", "narr"), f"{item['id']}.mp3")
        narr = (item.get("narration") or "").strip()
        if os.path.exists(audio):
            out.append(round(lead + probe(audio) + tail, 3))
        elif item.get("hold"):
            out.append(float(item["hold"]))
        elif narr:
            out.append(round(lead + len(narr) * 0.40 + tail, 3))
        else:
            out.append(blank)
    return out


def plan(story, trans=0.4):
    v = visible_from(story)
    t = compute_timeline(v, trans)
    t["visible"] = v
    return t


# ---------- 未定：渲染 ----------

def render(*_a, **_kw):
    sys.exit(
        "渲染未实现（骨架阶段）。先回答 references/open-questions.md 里的三块：\n"
        "  1. 画幅 9:16 还是 3:4  → 决定缩放链与能否复用长图素材\n"
        "  2. 配音形态（谁在讲、多长、引不引诗）→ 决定段时长来源\n"
        "  3. 字幕（逐字跟念白 / 只做章节卡）→ 决定叠层方式\n"
        "定完再写：zoompan（3× 上采样消顿挫）、xfade 链、字幕透明层 overlay、\n"
        "念白 amix、环境声六层包络、attached_pic 封面。\n"
        "时间轴部分已经能用：加 --plan-only 只看排期。")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("storyboard")
    ap.add_argument("--panels", default="panels")
    ap.add_argument("--narr", default="narr")
    ap.add_argument("--out", default="out.mp4")
    ap.add_argument("--trans", type=float, default=None, help="溶解秒数，默认取 storyboard 里的值")
    ap.add_argument("--plan-only", action="store_true", help="只打印时间轴，不渲染")
    a = ap.parse_args()

    with open(a.storyboard, encoding="utf-8") as f:
        story = yaml.safe_load(f)
    story["_narr_dir"] = a.narr
    trans = a.trans if a.trans is not None else float(story.get("video", {}).get("transition", 0.4))

    t = plan(story, trans)
    its = items(story)
    print(f"屏数 {len(t['segs'])}（含标题屏与收束屏）｜溶解 {trans} s｜总长 {t['total']} s")
    print(f"{'镜':<10}{'可见':>8}{'段长':>8}{'offset':>9}{'可见起':>9}{'来源':>8}")
    for i, v in enumerate(t["visible"]):
        off = t["offsets"][i - 1] if i else 0.0
        src = "实测" if os.path.exists(os.path.join(a.narr, f"{its[i]['id']}.mp3")) \
              else ("hold" if its[i].get("hold") else
                    ("按稿" if (its[i].get("narration") or "").strip() else "占位"))
        print(f"{its[i]['id']:<12}{v:>8.2f}{t['segs'][i]:>8.2f}"
              f"{off:>9.2f}{t['bounds'][i]:>9.2f}{src:>8}")
    missing = [x["id"] for x in its
               if not os.path.exists(os.path.join(a.narr, f"{x['id']}.mp3"))]
    if missing:
        print(f"\n无音频的屏：{len(missing)}/{len(its)}")
    noimg = [x["image"] for x in its if x.get("image") and not os.path.exists(x["image"])]
    if noimg:
        print(f"缺图 {len(noimg)} 张：{', '.join(noimg[:6])}{' …' if len(noimg) > 6 else ''}")

    if a.plan_only:
        print(json.dumps(t, ensure_ascii=False))
        return
    render(story, t, a)


if __name__ == "__main__":
    main()