#!/usr/bin/env python3
"""pages.yaml → storyboard.yaml：把四格长图裁成竖屏解说的分镜表、密度预算与信息层骨架。

用法：
    python3 -m scripts.plan_video <pages.yaml> [选项]

    --group N          每镜装几格（1–4），默认 2
    --pick p1:1-2,p2:4 指定每页取哪几格；不给则整页按 --group 切片
    --out FILE         输出，默认与 pages.yaml 同目录的 storyboard.yaml
    --emit             只打印每镜的出图段（拼成生图 prompt 用）
    --check            只跑门禁；有问题退出码 1

流程顺序是 **画面 → 文字稿 → 配音 → 合成**，所以这里 `narration` 一律留空，
等图出完、看清画面承载了什么再写。`info` 是信息层骨架，出图后逐镜填。
"""
from __future__ import annotations

import argparse
import os
import re
import sys

try:
    import yaml
except ImportError:  # pragma: no cover
    sys.exit("需要 PyYAML：pip install PyYAML")

# 依据见 references/open-questions.md（已定部分）
DENSITY_MAX = 4      # 每镜信息预算：格数 + 大事条数 + 2×(名句/判词) ≤ 4
SHOT_MIN, SHOT_MAX = 5, 14
SEC_PER_SHOT = 5.0   # 无稿时的粗估：每镜 5 秒
RATE = 0.40          # 有稿后改用：秒/字（雄厚配音 0.85 倍速实测）


def load(path):
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def panels_of(page):
    return page.get("panels") or []


def has_person(scene: str) -> bool:
    """纯静物格判据。母技能原话：纯静物格要删掉全部人物锚点，否则自己长出书童。"""
    kw = ("人", "僧", "道士", "青年", "男子", "文士", "使者", "内侍", "女子", "妇人",
          "少年", "老", "童", "客", "官", "将", "兵", "农", "渔", "夫", "妻",
          "母", "儿", "女", "他", "伊", "群", "众", "侍", "仆", "僧人", "道人")
    return any(k in scene for k in kw)


def parse_pick(spec):
    out = {}
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        m = re.match(r"^(\w+):([\d\-]+)$", part)
        if not m:
            sys.exit(f"--pick 格式错：{part}（应为 p1:2-4 或 p1:4）")
        pid, rng = m.group(1), m.group(2)
        if "-" in rng:
            a, b = rng.split("-")
            out.setdefault(pid, []).extend(range(int(a), int(b) + 1))
        else:
            out.setdefault(pid, []).append(int(rng))
    return out


def chunks(idxs, group):
    return [idxs[i:i + group] for i in range(0, len(idxs), group)]


def build(data, group, picks):
    meta = data.get("meta", {}) or {}
    shots = []
    for page in data.get("pages", []) or []:
        pid = page.get("id")
        ps = panels_of(page)
        idxs = picks.get(pid) if picks else list(range(1, len(ps) + 1))
        if picks and pid not in picks:
            continue
        for i in idxs:
            if not (1 <= i <= len(ps)):
                sys.exit(f"{pid} 没有第 {i} 格（本页只有 {len(ps)} 格）")
        for ci, chunk in enumerate(chunks(idxs, group)):
            cells = []
            for i in chunk:
                p = ps[i - 1]
                cells.append({"panel": i, "head": p.get("head", ""),
                              "scene": p.get("scene", ""),
                              "text": p.get("text", "")})
            sid = pid if len(chunks(idxs, group)) == 1 else f"{pid}-{ci + 1}"
            shots.append({
                "id": sid,
                "page": pid,
                "kicker": page.get("kicker", ""),
                "title": page.get("title", ""),
                "cells": cells,
                "image": f"sheets/{sid}.png",
                "layout": LAYOUTS[len(cells)]["name"],
                "sheet_ratio": LAYOUTS[len(cells)]["ratio"],
                "sheet_size": LAYOUTS[len(cells)]["size"],
                "info": {"year": None, "age": None, "reign": "",
                         "events": [], "quotes": [], "turn": ""},
                "narration": "",       # 出完图再写
                "zoom": "none",        # 信息层烤进画面就不许推拉
            })
    return meta, shots


# 竖屏 9:16（1080×1920）。出图只画格子，纸底由 PIL 垫——不在 prompt 里写"留白"，
# 母技能记过：写留白会把天空和主体一起挤走。
#
#   格数  出图比例      每格          贴进 1080×1920 后的纸底   可放文字
#   1     1:1   1080×1080            840 px                    4 行
#   2     3:4   1080×720 ×2          480 px                    2 行
#   3     9:16  1080×640 ×3            0                        只角标
#   4     9:16  540×960  ×4            0                        只角标
#
# 关键推论：**要放大事或名句，这张图最多 2 格**。3 格以上格子就占满画面了。
LAYOUTS = {
    1: {"name": "full",     "ratio": "1:1",  "size": (1080, 1080), "cell": None,
        "paper": 840, "text_lines": 4},
    2: {"name": "stack-2",  "ratio": "3:4",  "size": (1080, 1440), "cell": (1080, 720),
        "paper": 480, "text_lines": 2},
    3: {"name": "stack-3",  "ratio": "9:16", "size": (1080, 1920), "cell": (1080, 640),
        "paper": 0,   "text_lines": 0},
    4: {"name": "grid-2x2", "ratio": "9:16", "size": (1080, 1920), "cell": (540, 960),
        "paper": 0,   "text_lines": 0},
}
CELL_LABELS = {
    2: ["上半", "下半"],
    3: ["上段", "中段", "下段"],
    4: ["左上", "右上", "左下", "右下"],
}
SPLIT_TEXT = {
    2: "画面分为上下两个等高矩形，水平分割线在正中间",
    3: "画面分为上中下三个等高矩形，两条水平分割线在三等分处",
    4: "画面分为 2 行 2 列四个等大矩形，分割线在正中间",
}


QUOTE_MAX = 2         # 右上竖排名句上限，独立额度，不占卡片预算


def density(s):
    """卡片预算 = 格数 + 每条大事 1 + 每条作品 1 + 判词 2。

    名句不进卡片——它排在右上角竖排，是另一块地方，所以走 QUOTE_MAX 单独限。
    时空定位是角标，不计。
    """
    info = s["info"]
    return (len(s["cells"]) + len(info.get("events") or [])
            + len(info.get("works") or []) + (2 if info.get("turn") else 0))


def text_rows(s):
    """底部卡片要占几行。大事与作品各一行，判词两行。名句在右上，不算。"""
    info = s["info"]
    return (len(info.get("events") or []) + len(info.get("works") or [])
            + (2 if info.get("turn") else 0))


def est_total(shots):
    written = [s for s in shots if s["narration"]]
    if not written:
        return round(len(shots) * SEC_PER_SHOT, 1), "粗估（无稿，每镜 5 秒）"
    sec = sum(0.30 + len(s["narration"]) * RATE + 0.55 for s in shots)
    return round(sec, 1), "按稿估算"


def budget(shots, total, note):
    n = len(shots) + 2
    cells = sum(len(s["cells"]) for s in shots)
    chars = sum(len(s.get("narration") or "") for s in shots)
    narr = f"旁白 {chars} 字" if chars else "旁白待写"
    return (f"镜数 {len(shots)}（+标题屏+收束屏 = {n} 屏）｜"
            f"出图 {n} 张装 {cells} 格 ≈ {n * 4} 积分｜{narr}｜"
            f"预估 {total} 秒（{note}）")


def narr_budget(n_shots, total_max=120.0, title=3.2, end=2.5,
                lead=0.30, tail=0.55, rate=RATE):
    """每镜旁白的字数上限，由**总时长上限反推**，不是拍一个固定值。

    10 镜各写 40 字 = 169 秒，没人看完；同样 10 镜要压进 120 秒，
    每镜只能讲 26 字。**镜数越多，每镜越短**——这是写稿前就该知道的数。
    """
    if n_shots <= 0:
        return 0
    avail = total_max - title - end - n_shots * (lead + tail)
    return max(8, int(avail / n_shots / rate))


def check(shots, total, strict=False):
    problems, warns = [], []
    if not (SHOT_MIN <= len(shots) <= SHOT_MAX):
        problems.append(f"镜数 {len(shots)} 不在 {SHOT_MIN}–{SHOT_MAX}")
    if not (35 <= total <= 120):
        warns.append(f"预估 {total} 秒，落在 35–120 秒之外")
    budget_chars = narr_budget(len(shots))
    over = [f"{s['id']}({len(s['narration'])})"
            for s in shots if len(s.get("narration") or "") > budget_chars]
    if over:
        # 提示，不拦。旁白首先要是能说出口的完整句子；压不下去就让它长，
        # 不要为了时长把句子写成电报体（2026-12-15 用户："不要被视频长度限制死"）。
        warns.append(
            f"{len(over)} 镜超过 {budget_chars} 字/镜的参考值（{budget_chars} 是把全部"
            f"内容压进 120 秒算出来的）——按现在 {total} 秒成片即可，"
            f"要压时长就砍镜，别砍句子")
    for s in shots:
        if len(s["info"].get("quotes") or []) > QUOTE_MAX:
            problems.append(f"{s['id']} 右上竖排 {len(s['info']['quotes'])} 句 > {QUOTE_MAX}"
                            f"——竖排区放不下，删一句")
        d = density(s)
        if d > DENSITY_MAX:
            problems.append(
                f"{s['id']} 信息预算 {d} > {DENSITY_MAX}"
                f"（{len(s['cells'])} 格 + {len(s['info']['events'])} 大事 + "
                f"{len(s['info'].get('works') or [])} 作品 + "
                f"{2 if s['info']['turn'] else 0} 判词）"
                f"——减格或拆镜，别缩字号")
        room = LAYOUTS.get(len(s["cells"]), LAYOUTS[4])["text_lines"]
        need = text_rows(s)
        if need > room:
            problems.append(
                f"{s['id']} 要放 {need} 行信息，但 {len(s['cells'])} 格的纸底只够 "
                f"{room} 行——格子多了就没地方写字，减到 2 格以内或删文字")
        if not s["info"]["year"] and not s["info"]["reign"]:
            (problems if strict else warns).append(
                f"{s['id']} 缺时空定位（year/age/reign）")
        for c in s["cells"]:
            if not c["scene"]:
                problems.append(f"{s['id']} 第 {c['panel']} 格缺 scene")
            elif not has_person(c["scene"]):
                warns.append(f"{s['id']} 第 {c['panel']} 格是纯静物——出图 prompt "
                             f"里要删掉全部人物锚点")
        if strict and not s["narration"]:
            problems.append(f"{s['id']} 旁白未写")
    if strict:
        n = len(shots)
        print(f"写稿预算：{n} 镜 → 每镜 ≤{budget_chars} 字（压进 120 秒）；"
              f"想多讲就加镜，想长讲就砍镜")
    return problems, warns


def esc(v):
    if isinstance(v, str):
        return '"' + v.replace("\\", "\\\\").replace('"', '\\"') + '"'
    return json_inline(v)


def json_inline(v):
    import json
    return json.dumps(v, ensure_ascii=False)


def dump(meta, shots, path):
    L = ["# 由 plan_video.py 从 pages.yaml 生成。人工要做的事，按顺序：",
         "#   1. 删镜/并镜 —— 镜数 5–14；一页装几格按内容定，别一律 4 格",
         "#   2. 填 info —— year/age/reign 定位，events 大事，quotes 名句，turn 转折",
         "#      密度上限 4：格数 + 每条大事 1 + 每句名句或判词 2",
         "#   3. 出图（见 --emit），看图写 narration，再生成配音",
         "#   4. zoom 跟情绪走；信息层若烤进画面必须保持 none",
         "video:",
         f"  name: {esc(meta.get('name', ''))}",
         f"  subtitle: {esc(meta.get('subtitle', ''))}",
         "  canvas: [1080, 1920]",
         "  fps: 24",
         "  transition: 0.4",
         "",
         "title:",
         "  image: sheets/cover.png",
         "  card: true",
         f"  line: {esc(meta.get('name', ''))}",
         f"  sub: {esc(meta.get('subtitle', ''))}",
         "  narration: \"\"",
         "  hold: 3.2",
         "",
         "shots:"]
    for s in shots:
        inf = s["info"]
        L += [f"  - id: {s['id']}",
              f"    page: {s['page']}",
              f"    kicker: {esc(s['kicker'])}",
              f"    title: {esc(s['title'])}",
              f"    image: {s['image']}",
              f"    layout: {s['layout']}",
              f"    density: {density(s)} / {DENSITY_MAX}",
              "    cells:"]
        for c in s["cells"]:
            L += [f"      - panel: {c['panel']}",
                  f"        head: {esc(c['head'])}",
                  f"        scene: {esc(c['scene'])}"]
        L += ["    info:",
              f"      year: {json_inline(inf['year'])}",
              f"      age: {json_inline(inf['age'])}",
              f"      reign: {esc(inf['reign'])}",
              f"      events: {json_inline(inf['events'])}",
              f"      quotes: {json_inline(inf['quotes'])}",
              f"      turn: {esc(inf['turn'])}",
              "    narration: \"\"",
              f"    zoom: {s['zoom']}"]
    L += ["", "end:", "  image: sheets/cover.png", "  card: true",
          "  narration: \"\"", "  hold: 2.5", ""]
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(L))


def looks_like_storyboard(data):
    """自动识别输入：人工改完 storyboard.yaml 后要能复查密度与旁白，
    不能只能从 pages.yaml 重跑（那会把填好的 info 冲掉）。"""
    return isinstance(data, dict) and isinstance(data.get("shots"), list) \
        and bool(data.get("shots")) and "cells" in (data["shots"][0] or {})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pages", help="pages.yaml 或已填好的 storyboard.yaml")
    ap.add_argument("--group", type=int, default=2, help="每镜装几格 1–4")
    ap.add_argument("--pick", help="p1:1-2,p2:4")
    ap.add_argument("--out")
    ap.add_argument("--emit", action="store_true")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()

    if not (1 <= a.group <= 4):
        sys.exit("--group 只能是 1–4")

    data = load(a.pages)

    if looks_like_storyboard(data):
        meta = data.get("video", {}) or {}
        shots = data["shots"]
        for s in shots:
            s.setdefault("info", {})
            for k in ("events", "quotes"):
                s["info"].setdefault(k, [])
            for k in ("year", "age", "reign", "turn"):
                s["info"].setdefault(k, None if k in ("year", "age") else "")
            s.setdefault("cells", [])
        total, note = est_total(shots)
        problems, warns = check(shots, total, strict=True)
        print(f"复查：{meta.get('name', '')}｜{len(shots)} 镜｜{note}")
        print(f"预算：{budget(shots, total, note)}")
        for s in shots:
            print(f"  {s['id']:<8} {len(s['cells'])} 格 · 预算 {density(s)}/{DENSITY_MAX}"
                  f" · {s['info'].get('reign') or '—'}"
                  f" · 旁白 {len(s.get('narration') or '')} 字")
        for w in warns:
            print(f"  ⚠ {w}")
        for p in problems:
            print(f"  ✗ {p}")
        print("门禁不通过" if problems else "门禁通过：密度合规、定位齐全、旁白已写")
        sys.exit(1 if problems else 0)

    picks = parse_pick(a.pick) if a.pick else None
    meta, shots = build(data, a.group, picks)

    if a.emit:
        for s in shots:
            n = len(s["cells"])
            lay = LAYOUTS[n]
            print(f"--- {s['id']}｜{n} 格｜{lay['ratio']} {lay['size'][0]}×{lay['size'][1]}"
                  f"｜纸底 {lay['paper']} px 可放 {lay['text_lines']} 行 ---")
            if n > 1:
                print(f"  分割：{SPLIT_TEXT[n]}")
            lab = CELL_LABELS.get(n) or [f"第{k}段" for k in range(1, n + 1)]
            for i, c in enumerate(s["cells"], 1):
                tag = f"第{i}格（{lab[i - 1]}）" if n > 1 else "整幅"
                print(f"  {tag}：{c['scene']}")
            print()
        print(f"# 共 {len(shots)} 张图，装 {sum(len(s['cells']) for s in shots)} 格")
        print("# 风格头与角色卡照抄母技能；拼版只写几何分割，别写「四格科普漫画」")
        print("# 不在 prompt 里写留白——纸底由 PIL 垫，写留白会把天空和主体一起挤走")
        print("# 竖版拼版未验证（母技能十二套跑的是横版 1536×1024），先出 1 张测串场")
        return

    total, note = est_total(shots)
    problems, warns = check(shots, total, strict=a.check)
    print(f"对象：{meta.get('name', '')}（{meta.get('subtitle', '')}）")
    print(f"来源：{a.pages}")
    print(f"分镜：{len(shots)} 镜，每镜装 {a.group} 格 → "
          + ", ".join(f"{s['id']}({len(s['cells'])})" for s in shots))
    print(f"预算：{budget(shots, total, note)}")
    for w in warns:
        print(f"  ⚠ {w}")
    for p in problems:
        print(f"  ✗ {p}")

    if a.check:
        print("门禁不通过" if problems else "门禁通过：密度合规、定位齐全、旁白已写")
        sys.exit(1 if problems else 0)

    out = a.out or os.path.join(os.path.dirname(os.path.abspath(a.pages)), "storyboard.yaml")
    dump(meta, shots, out)
    print(f"写出：{out}")
    print("下一步：删并镜 → 填 info → 出图 → 看图写 narration → 配音 → 合成。")


if __name__ == "__main__":
    main()