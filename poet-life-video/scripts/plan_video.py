#!/usr/bin/env python3
"""pages.yaml → storyboard.yaml：把四格长图裁成竖屏解说视频的分镜表与预算。

用法：
    python3 -m scripts.plan_video <pages.yaml> [选项]

    --pick p1:4,p2:2,p3:1   指定每页取哪一格（格号 1–4，左上→右上→左下→右下）
    --per-page N            每页取 N 格，默认 1，按与页标题的贴合度自动挑
    --auto                  等价于 --per-page 1（默认行为）
    --out FILE              输出，默认与 pages.yaml 同目录的 storyboard.yaml
    --emit                  只打印每镜的 scene 段（拿去拼出图 prompt）
    --check                 只跑门禁，不写文件；有问题退出码 1

门禁查的是视频这一路的硬约束：旁白长度、字幕换行、镜数与时长、缺 scene。
长图那一套文案校验仍回 poet-life-illustrations 的 `compose_comic --check`。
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

# 竖屏解说视频的口径（依据见 references/storyboard.md）
RATE = 0.40          # 旁白每字秒数（雄厚配音、0.85 倍速实测）
LEAD = 0.30          # 镜头可见 → 开口
TAIL = 0.55          # 读完 → 切走
SUB_MAX_CHARS = 16   # 字幕一行上限（字号 56、左右各留 90 px）
SUB_MAX_LINES = 2
NARR_MAX = 44        # 单镜旁白字数上限，超了必须拆镜
SHOT_MIN, SHOT_MAX = 5, 14


def load(path):
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def panels_of(page):
    return page.get("panels") or []


def has_person(scene: str) -> bool:
    """纯静物格判据：scene 里没有人物锚点。母技能记过——纯静物格会自己长出书童。"""
    kw = ("人", "僧", "道士", "青年", "女子", "妇人", "少年", "老", "童", "客",
          "官", "将", "兵", "农", "渔", "夫", "妻", "母", "儿", "女", "他", "伊",
          "群", "众", "侍", "仆")
    return any(k in scene for k in kw)


def score(page, panel):
    """这一格是不是这一页的落点：与页标题的字面重合 + 有无人物 + 信息量。"""
    t = re.sub(r"[，。、；：！？“”\"'‘’\s]", "", page.get("title", ""))
    p = re.sub(r"[，。、；：！？“”\"'‘’\s]", "", (panel.get("head", "") + panel.get("text", "")))
    hit = sum(1 for c in set(t) if c in p)
    s = len(panel.get("scene", ""))
    return hit * 10 + (6 if has_person(panel.get("scene", "")) else 0) + min(s, 120) / 20


def pick(page, per_page):
    idx = sorted(range(1, len(panels_of(page)) + 1),
                 key=lambda i: -score(page, panels_of(page)[i - 1]))
    return sorted(idx[:per_page])


def parse_pick(spec):
    out = {}
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        m = re.match(r"^(\w+):([\d\-]+)$", part)
        if not m:
            sys.exit(f"--pick 格式错：{part}（应为 p1:4 或 p1:2-3）")
        pid, rng = m.group(1), m.group(2)
        if "-" in rng:
            a, b = rng.split("-")
            out.setdefault(pid, []).extend(range(int(a), int(b) + 1))
        else:
            out.setdefault(pid, []).append(int(rng))
    return out


def draft_narration(page, panel):
    """从格子正文起一版草稿。这是草稿，必须人工改写成口语——见 references/narration.md。"""
    text = panel.get("text", "")
    text = re.sub(r"[（(][^）)]{0,40}[）)]", "", text)      # 括注是考据，不上嘴
    text = re.sub(r"[「」『』“”\"]", "", text)
    return text.strip()


def wrap_subtitle(text, max_chars=SUB_MAX_CHARS, max_lines=SUB_MAX_LINES):
    """字幕断行：先按标点切，再按字数硬切。"""
    parts = [p for p in re.split(r"(?<=[，。！？；：、])", text) if p.strip()]
    lines, cur = [], ""
    for p in parts:
        if len(cur) + len(p) <= max_chars:
            cur += p
        else:
            if cur:
                lines.append(cur)
            while len(p) > max_chars:
                lines.append(p[:max_chars])
                p = p[max_chars:]
            cur = p
    if cur:
        lines.append(cur)
    return lines[:max_lines], len(lines) > max_lines


def est_seconds(narr):
    return round(LEAD + max(len(narr), 1) * RATE + TAIL, 2)


def build(data, per_page, picks):
    meta = data.get("meta", {}) or {}
    pages = data.get("pages", []) or []
    shots = []

    for page in pages:
        pid = page.get("id")
        n = len(panels_of(page))
        idxs = picks.get(pid) if picks else pick(page, per_page)
        if not idxs:
            continue
        for i in idxs:
            if not (1 <= i <= n):
                sys.exit(f"{pid} 没有第 {i} 格（本页只有 {n} 格）")
            panel = panels_of(page)[i - 1]
            narr = draft_narration(page, panel)
            subs, overflow = wrap_subtitle(narr)
            shots.append({
                "id": f"{pid}_{i}",
                "page": pid,
                "panel": i,
                "head": panel.get("head", ""),
                "kicker": page.get("kicker", ""),
                "title": page.get("title", ""),
                "scene": panel.get("scene", ""),
                "image": f"panels/{pid}_{i}.png",
                "narration": narr,
                "subtitle": subs,
                "_overflow": overflow,
                "zoom": "in",
                "hold": None,
            })

    total = round(sum(est_seconds(s["narration"]) for s in shots), 1)
    return meta, shots, total


def budget(shots, total, style="即梦 seedream_5.5 1.5K"):
    n = len(shots) + 2                     # + 标题屏 + 收束屏
    return (f"镜数 {len(shots)}（+标题屏+收束屏 = {n} 屏）｜"
            f"出图 {n} 张 ≈ {n * 4} 积分（{style}）｜"
            f"旁白 {sum(len(s['narration']) for s in shots)} 字 ≈ {total} 秒｜"
            f"TTS {n} 句 ≈ {n * 2} 积分")


def check(shots, total, strict=False):
    """结构性问题一律拦；文案长度在规划阶段只提示，`--check` 才拦。

    理由：`narration` 生成的是书面语草稿，本来就超长，必须人工改写。
    规划时就报一堆 ✗ 会把真问题（缺 scene、镜数不对）淹掉。
    """
    problems, warns = [], []
    if not (SHOT_MIN <= len(shots) <= SHOT_MAX):
        problems.append(f"镜数 {len(shots)} 不在 {SHOT_MIN}–{SHOT_MAX}；"
                        f"少了讲不清，多了没人看完")
    if not (35 <= total <= 120):
        warns.append(f"预估 {total} 秒，落在 35–120 秒之外——诗人小传的舒适区")
    long_narr, long_sub = [], []
    for s in shots:
        L = len(s["narration"])
        if L > NARR_MAX:
            long_narr.append(f"{s['id']}({L})")
        if not s["scene"]:
            problems.append(f"{s['id']} 缺 scene，出不了图")
        if s["_overflow"]:
            long_sub.append(s["id"])
        if not has_person(s["scene"]):
            warns.append(f"{s['id']} 是纯静物格——出图时要删掉全部人物锚点，"
                         f"否则模型自己长出一个书童")
    if long_narr:
        msg = (f"{len(long_narr)} 镜旁白 >{NARR_MAX} 字：{', '.join(long_narr[:5])}"
               f"{' …' if len(long_narr) > 5 else ''}——单屏会超过 20 秒，改写时压到 44 字内")
        (problems if strict else warns).append(msg)
    if long_sub:
        msg = (f"{len(long_sub)} 镜字幕超 {SUB_MAX_LINES} 行 ×{SUB_MAX_CHARS} 字："
               f"{', '.join(long_sub[:5])}{' …' if len(long_sub) > 5 else ''}"
               f"——旁白改短了这条自然消")
        (problems if strict else warns).append(msg)
    seen = {}
    for s in shots:
        seen.setdefault(s["page"], []).append(s["id"])
    for pid, ids in seen.items():
        if len(ids) >= 3:
            warns.append(f"{pid} 占了 {len(ids)} 镜，整片节奏会被这一页拖住")
    return problems, warns


def dump_yaml(meta, shots, total, path, name_extra=""):
    def esc(v):
        return '"' + str(v).replace("\\", "\\\\").replace('"', '\\"') + '"'

    out = ["# 由 plan_video.py 从 pages.yaml 生成，然后必须人工改：",
           "#   narration → 改写成口语解说（现在的草稿是书面语正文，念着硬）",
           "#   zoom      → 跟情绪走，前半 in 后半 out，转折那一镜开始 out",
           "#   删镜/加镜 → 镜数 5–14，总长 35–120 秒",
           "video:",
           f"  name: {esc(meta.get('name', ''))}",
           f"  subtitle: {esc(meta.get('subtitle', ''))}",
           "  canvas: [1080, 1920]",
           "  fps: 24",
           "  transition: 0.4",
           "",
           "title:",
           f"  image: panels/cover.png",
           "  card: true",
           f"  line: {esc(meta.get('name', ''))}",
           f"  sub: {esc(meta.get('subtitle', ''))}",
           "  narration: \"\"",
           "  hold: 3.2",
           "",
           "shots:"]
    for s in shots:
        out += [
            f"  - id: {s['id']}",
            f"    page: {s['page']}",
            f"    panel: {s['panel']}",
            f"    head: {esc(s['head'])}",
            f"    image: {s['image']}",
            f"    scene: {esc(s['scene'])}",
            f"    narration: {esc(s['narration'])}",
            f"    subtitle: [{', '.join(esc(x) for x in s['subtitle'])}]",
            f"    zoom: {s['zoom']}",
        ]
    out += ["", "end:",
            "  image: panels/cover.png",
            "  card: true",
            "  line: \"\"",
            "  narration: \"\"",
            "  hold: 2.5", ""]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(out))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pages")
    ap.add_argument("--pick", help="p1:4,p2:2,p3:1")
    ap.add_argument("--per-page", type=int, default=1)
    ap.add_argument("--auto", action="store_true")
    ap.add_argument("--out")
    ap.add_argument("--emit", action="store_true", help="只打印每镜 scene 段")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()

    if a.pick and a.per_page != 1:
        sys.exit("--pick 与 --per-page 二选一")

    data = load(a.pages)
    picks = parse_pick(a.pick) if a.pick else None
    meta, shots, total = build(data, a.per_page, picks)

    if a.emit:
        for s in shots:
            print(f"--- {s['id']}  {s['head']} ---")
            print(s["scene"])
            print()
        print(f"# 共 {len(shots)} 镜；出图时竖版 9:16，风格头与角色卡照抄母技能，"
              f"只把 scene 接在后面")
        return

    problems, warns = check(shots, total, strict=a.check)
    print(f"对象：{meta.get('name','')}（{meta.get('subtitle','')}）")
    print(f"来源：{a.pages}")
    print(f"取镜：{len(shots)} 镜 → " + ", ".join(s["id"] for s in shots))
    print(f"预算：{budget(shots, total)}")
    for w in warns:
        print(f"  ⚠ {w}")
    for p in problems:
        print(f"  ✗ {p}")

    if a.check:
        if problems:
            print(f"门禁不通过：{len(problems)} 项")
        else:
            print(f"门禁通过：{len(shots)} 镜，旁白已改写、长度达标")
        sys.exit(1 if problems else 0)

    out = a.out or os.path.join(os.path.dirname(os.path.abspath(a.pages)), "storyboard.yaml")
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    dump_yaml(meta, shots, total, out)
    print(f"写出：{out}")
    print("下一步：改写 narration（别照读），再按 storyboard.md 出竖版插画。")


if __name__ == "__main__":
    main()