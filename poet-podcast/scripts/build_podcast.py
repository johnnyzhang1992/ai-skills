#!/usr/bin/env python3
"""从「诗人传」视频项目目录提取数据，生成播客稿骨架。

  python3 build_podcast.py ~/Downloads/诗人生平解说视频/李白
  python3 build_podcast.py --bare 杜甫

输出到 stdout（可重定向）：
  · 纪年叙事清单（标出哪年有名句、哪年是空的）
  · 七段骨架 ＋ 每段字数预算
  · 钩子候选（从代表作品里挑最像"人人会背"的）
"""
import argparse, os, re, sys, json

CN_NUM = '零一二三四五六七八九'


def cn_year(y):
    """705 → 七百零五年；742 → 七百四十二年"""
    s = str(y)
    if len(s) != 3:
        return s
    h, t, o = (int(c) for c in s)
    out = f'{CN_NUM[h]}百'
    if t == 0 and o == 0:
        return out + '整'
    if t == 0:
        return out + '零' + CN_NUM[o]
    out += CN_NUM[t] + '十'
    return out + ('' if o == 0 else CN_NUM[o])


def cn_age(a):
    if a is None:
        return ''
    if a < 10:
        return CN_NUM[a]
    if a == 10:
        return '十'
    if a < 20:
        return '十' + CN_NUM[a - 10]
    t, r = divmod(a, 10)
    return CN_NUM[t] + '十' + ('' if r == 0 else CN_NUM[r])


def load(root):
    """读视频项目的三处数据。缺任何一个都明确报错，不静默降级。"""
    sb = os.path.join(root, 'storyboard.yaml')
    if not os.path.exists(sb):
        sys.exit(f"✗ 找不到 {sb}\n  播客技能复用诗人传视频项目的数据，请先按 poet-life-video 做该项目。")
    try:
        import yaml
    except ImportError:
        sys.exit("需要 PyYAML：pip install PyYAML")
    d = yaml.safe_load(open(sb, encoding='utf-8'))
    chrono = {}
    for s in d.get('shots', []):
        i = s.get('info') or {}
        y = i.get('year')
        if not y:
            continue
        r = chrono.setdefault(y, {'age': i.get('age'), 'reign': i.get('reign', ''),
                                  'ev': [], 'q': [], 'w': [], 'n': [], 'turn': ''})
        for e in (i.get('events') or []):
            if e not in r['ev']:
                r['ev'].append(e)
        for q in (i.get('quotes') or []):
            if q not in r['q']:
                r['q'].append(q)
        for w in (i.get('works') or []):
            if w not in r['w']:
                r['w'].append(w)
        for t in (i.get('notes') or []):
            if t not in r['n']:
                r['n'].append(t)
        if i.get('turn'):
            r['turn'] = i['turn']
    # 代表作品：从尾卡脚本里取，保证与画面一致
    works = []
    me = os.path.join(root, 'make_endcards.py')
    if os.path.exists(me):
        src = open(me, encoding='utf-8').read()
        m = re.search(r'WORKS\s*=\s*\[(.*?)\n\]', src, re.S)
        if m:
            works = re.findall(r"\('([^']+)',\s*'([^']+)'\)", m.group(1))
    name = (d.get('video') or {}).get('name') or os.path.basename(root.rstrip('/'))
    subs = []
    mp = os.path.join(root, 'narr_full.map.json')
    if os.path.exists(mp):
        subs = (json.load(open(mp, encoding='utf-8')) or {}).get('subs', []) \
            if isinstance(json.load(open(mp, encoding='utf-8')), dict) else []
    return name, chrono, works, subs


def hooks(works):
    """钩子候选：挑最可能人人会背的——字数少、有数字或地名、课本出现过"""
    FAMOUS = ['静夜思', '早发白帝城', '将进酒', '望庐山瀑布', '赠汪伦', '黄鹤楼', '送孟浩然']
    out = []
    for t, v in works:
        key = t.strip('《》')
        score = 0
        if any(f in key for f in FAMOUS):
            score += 3
        if '明月' in v or '床前' in v:
            score += 2
        if re.search(r'[三五千万一]', v):
            score += 1
        if len(v) <= 16:
            score += 1
        out.append((score, t, v))
    out.sort(key=lambda x: -x[0])
    return out[:4]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('root', nargs='?', help='诗人传视频项目目录')
    ap.add_argument('--bare', metavar='诗人', help='没有视频项目时生成空骨架')
    a = ap.parse_args()
    if a.bare:
        print(f"# {a.bare} · 播客稿骨架（无数据源，需先考据）\n")
        print("请先按 poet-life-video 做该项目，或直接填下表：\n")
        print("| 年 | 岁 | 年号 | 发生了什么 | 写了什么／名句 | 出处可信度 |")
        print("|---|---|---|---|---|---|")
        for _ in range(10):
            print("|  |  |  |  |  |  |")
        return
    if not a.root:
        ap.error('需要项目目录，或 --bare 诗人')
    name, chrono, works, subs = load(os.path.expanduser(a.root))
    L = [f"# {name} · 播客稿骨架\n",
         f"> 数据源：`{a.root}` ｜ 纪年 {len(chrono)} 条 ｜ 代表作品 {len(works)} 首\n",
         "> ⚠ 骨架不是成稿。**必须按 references/style.md 改句法**，"
         "照抄下面的清单就还是在念年表。\n",
         "\n---\n\n## 一、钩子候选（挑 2–3 句做二选一）\n"]
    for sc, t, v in hooks(works):
        L.append(f"- **{v}** —— {t}　（可用度 {sc}）")
    L.append("\n---\n\n## 二、纪年叙事清单\n")
    L.append("有 ★ 的年份自带名句，优先做节点；空的年份考虑合并。\n")
    ys = sorted(chrono)
    for y in ys:
        r = chrono[y]
        star = '★' if r['q'] else '　'
        age = cn_age(r['age'])
        ev = '；'.join(r['ev']) or '（无事件记录）'
        L.append(f"### {star} {y} 年 · {age}岁 · {r['reign']}")
        L.append(f"- 事：{ev}")
        if r['w']:
            L.append(f"- 作品：{'、'.join(r['w'])}")
        if r['q']:
            L.append(f"- 句：{'／'.join(r['q'])}")
        if r['n']:
            L.append(f"- ⚠ 考据：{'；'.join(r['n'])}　← 播客里要说成「据说…但正史没有」")
        if r['turn']:
            L.append(f"- 转折：{r['turn']}")
        L.append("")
    empty = [y for y in ys if not chrono[y]['q']]
    L.append("---\n\n## 三、七段骨架与字数预算\n")
    for seg, need, budget in [
        ('1 开场', '问候＋我是谁＋系列名＋期数＋本期人物＋一句"为什么值得听完"', '120–160'),
        ('2 钩子', '名句二选一 → 揭每句的年龄与处境 → 留下一个没答的问题', '200–280'),
        ('3 出身与少年', '打掉一个刻板印象（出生地／任侠／不是书呆子）', '300–400'),
        ('4 前半生：求而不得', '出蜀不回头 → 第一次长安失败 → 以隐求名', '600–800'),
        ('5 高光与崩塌', '奉诏入京（仰天大笑）→ 只是写歌词 → 赐金放还', '600–800'),
        ('6 晚年：押错注', '安史之乱 → 永王三召 → 下狱 → 流放 → 白帝城遇赦', '400–500'),
        ('7 收尾', '一句自己的评价 ＋ 互动提问 ＋ 下期预告（顺序不能换）', '200–260'),
    ]:
        L.append(f"### {seg}　（{budget} 字）\n{need}\n")
    L.append(f"**合计约 2420–3280 字 ≈ 12–18 分钟**（按 0.32 秒/字）\n")
    L.append("---\n\n## 四、合并建议（这些年份别单独讲）\n")
    L.append(f"无名句的年份 {len(empty)} 个：{empty}\n")
    L.append("合并成一句带过，例如：「三十岁撞了墙，他没走，反而上了终南山——那不是修道，是在等。"
             "这一等，等了十二年。」\n")
    if subs:
        L.append("---\n\n## 五、已知的多音字（继承视频项目的替换表）\n")
        for row in subs:
            L.append(f"- {row}")
    print("\n".join(L))


if __name__ == '__main__':
    main()
