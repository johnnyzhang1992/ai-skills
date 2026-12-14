#!/usr/bin/env python3
"""年号 ↔ 公元 对照，与虚岁推算。数据在 `data/nianhao.csv`。

用法：
    python3 -m scripts.nianhao 742                  # 单年 → 天宝元年（壬午）
    python3 -m scripts.nianhao 742 --month 1        # 按正月判（年内改元时结果不同）
    python3 -m scripts.nianhao --reign 天宝          # 年号 → 起讫
    python3 -m scripts.nianhao --fill sb.yaml        # 用 year 回填 reign/age，报冲突
    python3 -m scripts.nianhao --check sb.yaml       # 只校验，不写；有错退出码 1
    python3 -m scripts.nianhao --span 701-762        # 一段生平跨了哪些年号

为什么需要它：「天宝十二载」这种写法是这类视频质感的主要来源之一，而**手填极易错**——
天宝三载起改「年」为「载」、乾元元年又改回「年」，一年之内改元的（684、712、762）更麻烦。
表里带改元月份，脚本按月份判，并把「该年有多个年号」标出来让人复核。

数据源：chengrang.com 历代年号表（隋唐、宋），与《唐朝年號列表》（维基）、
《宋朝年号》（百度百科）、中国历代纪元表交叉核对。
覆盖：隋、唐（含武周）、北宋、南宋。**三国两晋南北朝、五代十国、辽夏金、元明清未收**。
"""
from __future__ import annotations

import argparse
import csv
import os
import sys

try:
    import yaml
except ImportError:  # pragma: no cover
    sys.exit("需要 PyYAML：pip install PyYAML")

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "nianhao.csv")
GAN = "甲乙丙丁戊己庚辛壬癸"
ZHI = "子丑寅卯辰巳午未申酉戌亥"
NUM = "元一二三四五六七八九十"


def load(path=DATA):
    rows = []
    with open(path, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            z, zz = (r["载年范围"].split("-") if r["载年范围"] else [None, None])
            rows.append({
                "朝代": r["朝代"], "年号": r["年号"], "君主": r["君主"],
                "起年": int(r["起年"]), "起月": int(r["起月"]),
                "止年": int(r["止年"]), "止月": int(r["止月"]),
                "载": (int(z), int(zz)) if z else None,
                "备注": r["备注"],
            })
    return rows


def ganzhi(year):
    i = (year - 4) % 60
    return GAN[i % 10] + ZHI[i % 12]


def cn_num(n):
    """1→元，2→二，11→十一，21→二十一。"""
    if n == 1:
        return "元"
    if n <= 10:
        return NUM[n]
    if n < 20:
        return "十" + NUM[n - 10]
    t, o = divmod(n, 10)
    return NUM[t] + "十" + (NUM[o] if o else "")


def label(row, seq):
    """年号 + 序数 + 年/载。载年范围命中就写「载」。"""
    suf = "载" if (row["载"] and row["载"][0] <= seq <= row["载"][1]) else "年"
    return f"{row['年号']}{cn_num(seq)}{suf}"


def resolve(year, month=6, rows=None):
    """该年该月行用的年号。month 默认 6（年中），因为只给公元年时多数月份落在后一个年号里。"""
    rows = rows if rows is not None else load()
    hits = [r for r in rows if (r["起年"], r["起月"]) <= (year, month) <= (r["止年"], r["止月"])]
    if not hits:
        return None
    # 同一年内多个年号都在时段里（少见），取起得最晚的那个
    hit = max(hits, key=lambda r: (r["起年"], r["起月"]))
    seq = year - hit["起年"] + 1
    same_year = [r for r in rows if r["起年"] == year and r["年号"] != hit["年号"]]
    return {
        "year": year, "month": month, "reign": hit["年号"], "seq": seq,
        "label": label(hit, seq), "朝代": hit["朝代"], "君主": hit["君主"],
        "ganzhi": ganzhi(year), "multi": bool(same_year),
        "also": [r["年号"] for r in same_year], "note": hit["备注"],
    }


def xu_sui(birth, year):
    """虚岁：出生那年算一岁。与 pages.yaml 的口径一致（李白 701 生，742 年自述四十二岁）。"""
    return year - birth + 1


def fmt(r):
    if not r:
        return "（表内无此年，可能落在未收的朝代）"
    s = f"{r['year']} 年　{r['label']}　{r['ganzhi']}年　（{r['朝代']}·{r['君主']}）"
    if r["multi"]:
        s += f"\n   ⚠ 该年改元，还用过：{'、'.join(r['also'])}——按事件实际月份定"
    if r["note"]:
        s += f"\n   注：{r['note']}"
    return s


def each_year(a, b, rows=None):
    """一年一个年号，逐列。年内改元的标出来。"""
    rows = rows if rows is not None else load()
    out = []
    for y in range(a, b + 1):
        r = resolve(y, 6, rows)
        out.append((y, r["label"] if r else "—", bool(r and r["multi"])))
    return out


def apply_to_storyboard(path, fill, rows, birth=None):
    bad, filled = [], 0
    with open(path, encoding="utf-8") as f:
        d = yaml.safe_load(f)
    if birth is None:
        m = (d.get("video", {}).get("subtitle") or "").replace("—", "-")
        nums = [int(x) for x in __import__("re").findall(r"\d{3,4}", m)]
        birth = nums[0] if nums else None
    for s in d.get("shots", []) or []:
        info = s.setdefault("info", {})
        y = info.get("year")
        if not y:
            bad.append(f"{s['id']} 没填 year")
            continue
        r = resolve(int(y), info.get("month") or 6, rows)
        if not r:
            bad.append(f"{s['id']} {y} 年不在表内")
            continue
        want = r["label"]
        have = (info.get("reign") or "").strip()
        if have and have != want:
            bad.append(f"{s['id']} 写的「{have}」应为「{want}」（{y}）"
                       + (f"；该年还用过 {'、'.join(r['also'])}" if r["multi"] else ""))
        if birth:
            a = xu_sui(birth, int(y))
            if info.get("age") and int(info["age"]) != a:
                bad.append(f"{s['id']} 年龄 {info['age']} 与生年 {birth} 不符，虚岁应为 {a}")
            if fill:
                info["age"] = a
        if r["multi"]:
            bad.append(f"{s['id']} {y} 年内改元（{'、'.join([r['reign']] + r['also'])}），"
                       f"脚本按年中取「{want}」，请按事件月份复核")
        if fill:
            info["reign"] = want
            filled += 1
    if fill:
        with open(path, "w", encoding="utf-8") as f:
            yaml.safe_dump(d, f, allow_unicode=True, sort_keys=False, width=100)
    return filled, bad, birth


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("year", nargs="?", type=int)
    ap.add_argument("--month", type=int, default=6)
    ap.add_argument("--reign", help="反查年号起讫")
    ap.add_argument("--span", help="如 701-762，列出这段生平跨的年号")
    ap.add_argument("--fill", metavar="SB.yaml", help="用 year 回填 reign/age")
    ap.add_argument("--check", metavar="SB.yaml", help="只校验不写")
    ap.add_argument("--birth", type=int, help="生年，算虚岁；不给则从 video.subtitle 取")
    a = ap.parse_args()
    rows = load()

    if a.reign:
        for r in rows:
            if a.reign in r["年号"]:
                print(f"{r['年号']}　{r['朝代']}·{r['君主']}　"
                      f"{r['起年']}.{r['起月']}–{r['止年']}.{r['止月']}　{r['备注']}")
        return
    if a.span:
        x, y = (int(t) for t in a.span.split("-"))
        cur = None
        for yy, lb, multi in each_year(x, y, rows):
            key = lb[:-1] if lb and lb[-1] in "年载" else lb
            if key != cur:
                print(f"── {key}")
                cur = key
            print(f"   {yy}  {lb}" + ("　⚠ 年内改元" if multi else ""))
        return
    if a.fill or a.check:
        filled, bad, birth = apply_to_storyboard(
            a.fill or a.check, bool(a.fill), rows, a.birth)
        print(f"生年 {birth or '未知（--birth 指定）'}")
        if a.fill:
            print(f"回填 {filled} 镜的 reign/age")
        for b in bad:
            print(f"  ⚠ {b}")
        if not bad:
            print("纪年全部自洽")
        sys.exit(1 if (bad and a.check) else 0)
    if a.year:
        print(fmt(resolve(a.year, a.month, rows)))
        return
    ap.print_help()


if __name__ == "__main__":
    main()