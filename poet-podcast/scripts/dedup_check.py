#!/usr/bin/env python3
"""跨期句式查重 —— 防止把上一期的模板句抄进这一期。

踩过的坑：杜甫期开场照抄了李白期的「先说一句可能让你不太舒服的话」，
第二章开头照抄「先说他打哪儿来」，结尾整段照抄「最后问你一句：你最早
背会的是他哪一句？…评论区告诉我…」。写完自己看不出来，因为单看每期都通顺。

用法：
    python3 dedup_check.py 杜甫-播客稿.md --against ~/Downloads/诗人传/*/
    python3 dedup_check.py 杜甫-播客稿.md --against 李白-播客稿.md 王维-播客稿.md

输出三档：
  ⚠ 逐字相同   —— 必须改
  △ 骨架相同   —— 模板句（换掉人名数字就一样），看情况改
  · 口头禅密度 —— 本期内部重复，超阈值报警
"""
import re, sys, argparse, glob, os
from pathlib import Path

# 系列固定环节：这些是仪式感，允许跨期重复
ALLOW = ['我是小张', '今天我们讲', '注意保暖', '春安', '夏日安好', '秋安']

# 讲解工具词：单期出现次数有上限，跨期重复无所谓
STOPWORDS = ['翻译成人话', '我认为是', '说白了就是', '就是', '然后', '其实',
             '那年', '后来', '注意', '有意思的是', '记住这句']
STOP_LIMIT = {'我认为是': 2, '就是': 12, '翻译成人话': 2, '然后': 8,
              '其实': 4, '说白了就是': 2, '注意': 3}


def sentences(path):
    t = Path(path).read_text(encoding='utf-8')
    t = re.sub(r'^#.*$', '', t, flags=re.M)          # 标题行不进 TTS
    out = []
    for s in re.split(r'[。！？\n]', t):
        s = s.strip().strip('「」“”—、，：； ')
        if len(s) >= 6:
            out.append(s)
    return out


def frame(s):
    """抽句式骨架：汉字换成 □，数字换成 #，留下标点和虚词结构。"""
    s = re.sub(r'[0-9０-９]', '#', s)
    # 只保留功能词，实词压成点
    keep = set('了着过吗呢吧啊嘛哦呀的是在就都也还又才把被给让和不没这那什么怎么')
    return ''.join(c if (c in keep or not '\u4e00' <= c <= '\u9fff') else '□' for c in s)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('script')
    ap.add_argument('--against', nargs='+', required=True,
                    help='往期稿文件或目录（目录会找 *-播客稿.md）')
    args = ap.parse_args()

    cur = sentences(args.script)
    others = []
    for p in args.against:
        p = os.path.expanduser(p)
        if os.path.isdir(p):
            others += glob.glob(os.path.join(p, '*', '*播客稿.md'))
        else:
            others.append(p)
    others = [o for o in others if os.path.abspath(o) != os.path.abspath(args.script)]

    prev = {}
    for o in others:
        for s in sentences(o):
            prev.setdefault(s, os.path.basename(o))

    print(f"本期 {len(cur)} 句 ｜ 比对 {len(others)} 期\n")

    hard = [(s, prev[s]) for s in cur if s in prev
            and not any(a in s for a in ALLOW)]
    print("=== ⚠ 逐字相同（必须改）===")
    for s, src in hard:
        print(f"  「{s[:60]}」  ← 来自 {src}")
    if not hard:
        print("  无 ✓")

    prevf = {}
    for o in others:
        for s in sentences(o):
            prevf.setdefault(frame(s), (s, os.path.basename(o)))
    soft = []
    for s in cur:
        f = frame(s)
        if f in prevf and s not in prev and len(f) > 12 \
                and not any(a in s for a in ALLOW):
            soft.append((s, prevf[f]))
    print("\n=== △ 骨架相同（模板句，考虑改写）===")
    for s, (ps, src) in soft:
        print(f"  本期：{s[:52]}")
        print(f"  {src}：{ps[:52]}\n")
    if not soft:
        print("  无 ✓")

    # 第三层：连续共同片段 ≥10 字。嵌在长句里的模板句，逐字和骨架都抓不到。
    print("\n=== ▽ 连续共同片段 ≥10 字（嵌在长句里的模板句）===")
    prevtxt = {o: ' '.join(sentences(o)) for o in others}
    frags = []
    for sent in cur:
        if any(a in sent for a in ALLOW):
            continue
        best, bsrc = '', ''
        for o, pt in prevtxt.items():
            for L in range(len(sent), 9, -1):          # 从长往短试，拿到就收
                hit = False
                for i in range(0, len(sent) - L + 1):
                    if sent[i:i + L] in pt:
                        if L > len(best):
                            best, bsrc = sent[i:i + L], os.path.basename(o)
                        hit = True
                        break
                if hit:
                    break
        if best:
            frags.append((best, bsrc))
    seen = []
    for frag, src in frags:
        if any(frag in x for x in seen):
            continue
        seen.append(frag)
        print(f"  「{frag}」  ← {src}")
    if not seen:
        print("  无 ✓")

    print("\n=== · 本期口头禅密度 ===")
    n = sum(len(re.sub(r'\s', '', s)) for s in cur)
    bad = 0
    for w, lim in STOP_LIMIT.items():
        c = sum(1 for s in cur if w in s)
        flag = '✓' if c <= lim else f'⚠ 超 {lim}'
        if c > lim:
            bad += 1
        print(f"  「{w}」×{c}/{lim} {flag}")
    print(f"\n结论：{'可以交' if not hard and not bad and not seen else '先改再交'}"
          f"{'（骨架重复仅供参考）' if soft else ''}")
    return 1 if hard or bad or seen else 0


if __name__ == '__main__':
    sys.exit(main())
