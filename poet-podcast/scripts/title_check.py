#!/usr/bin/env python3
"""章节标题核对 —— 标题引了哪句诗，正文就必须出现哪句诗。

踩过的坑（两次）：
  李白期第七章 标题「安能摧眉折腰事权贵」，正文里根本没这句；
  杜甫期第四章 标题「冠盖满京华，斯人独憔悴」，用户删掉解释段后正文没了；
  杜甫期第八章 标题「妻孥怪我在，惊定还拭泪」，正文只引了前半。

听众看着章节名点进去，结果那句诗没出现 —— 标题就成了空头支票。

用法：python3 title_check.py 杜甫-播客稿.md
"""
import re, sys
from pathlib import Path


def clean(x):
    return re.sub(r'[，。、；：！？…—·\s“”"\'「」]', '', x)


def main(path):
    src = Path(path).read_text(encoding='utf-8')
    blocks = re.split(r'\n## ', src)[1:]
    if not blocks:
        print('  没找到 ## 章节标题')
        return 1
    bad = 0
    for b in blocks:
        title = b.split('\n')[0].strip()
        body = clean('\n'.join(b.split('\n')[1:]))
        m = re.search(r'「(.+?)」', title)
        if not m:
            print(f"  · {title}   （白话标题，无需核对）")
            continue
        # 标题里的诗可能被逗号拆成两截，正文里也常分开引 —— 必须逐截查
        parts = [p for p in re.split(r'[，。、]', m.group(1)) if p]
        miss = [p for p in parts if clean(p) not in body]
        if miss:
            bad += 1
            print(f"  ⚠ {title}\n      正文缺：{'、'.join(miss)}")
        else:
            print(f"  ✓ {title}")
    print(f"\n  {'全部通过 ✓' if not bad else f'{bad} 章标题开了空头支票，改标题或补正文'}")
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1]))
