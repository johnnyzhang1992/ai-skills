#!/usr/bin/env python3
"""扫一遍生成的提示词，把历期踩过的坑变成自动报错。

用法：
    python3 check_prompts.py .            # 扫当前目录的 fN-prompt.txt
    python3 check_prompts.py . --strict    # 把「偏长」也算失败

为什么要有这个：这些教训散在十几个 commit 里，下次开工靠"记得去翻"等于没有。
跑一次 3 秒，比事后重出 3 分一张的图便宜。
"""
import os
import re
import sys
import glob
from collections import Counter

# ── 检查表：每条都是真实付过积分的错 ──────────────────────────────
RULES = [
    # (正则, 级别, 说明)
    (r'画面高(?:度)?约?[一二三四五六七八九十0-9]+分之', 'ERR',
     '模型不认比例数字。改成物理关系：「门屋屋檐压在他头顶上方」「比路旁树矮得多」'),

    (r'按角色卡|同上|如前所述|同前|参见上文', 'ERR',
     '空引用——拼装脚本是逐段 concat，模型看不到你的变量表。要么把该块拼进收尾，'
     '要么逐字写进这一帧'),

    (r'情绪落点|（题眼）|这是全组最暖的一帧|以人的身高为尺', 'WARN',
     '元话语。画面里看不见的东西，模型执行不了'),

    (r'上方留白|留出空白|留白处|空白区域', 'ERR',
     '写留白会把天空和主体一起挤走。信息层走独立透明叠层，不靠画面留空'),

    (r'不画五官|无需五官', 'WARN',
     '若模型仍把人物画大，就交出无脸男。要么真缩小（用「只有指甲盖大小、剪影交代」），'
     '要么逐样点名五官（眼、眉、鼻、口都要有）'),

    (r'天是阴的|阴天|灰蓝的天', 'WARN',
     '天气假设是「这首诗的」不是「这个支线的」。诗句含「晴/晖/日照/薄暮」时照抄会画反'),
]

# 袍色冲突：同一份提示词里出现两种袍色 = 模型必崩一个
ROBE = r'素白\S{0,6}袍|青灰\S{0,6}袍|石青\S{0,6}袍|深灰\S{0,4}袍|土黄\S{0,6}袍|月白\S{0,6}袍'


def check(path, strict=False):
    txt = open(path, encoding='utf-8').read()
    sid = os.path.basename(path).split('-')[0]
    issues = []
    n = len(txt.replace('\n', '').replace(' ', ''))
    if n > 1000:
        issues.append(('ERR', f'字数 {n} 超 1000 打回线——共享块太肥，先砍与参考图重复的部分'))
    elif n > 900:
        issues.append((('ERR' if strict else 'WARN'), f'字数 {n} 偏长，模型可能丢约束'))

    for pat, lv, why in RULES:
        m = re.search(pat, txt)
        if m:
            issues.append((lv, f'命中「{m.group(0)[:24]}」→ {why}'))

    # 袍色冲突
    cols = set(re.findall(ROBE, txt))
    kinds = {c[:2] for c in cols}
    if len(kinds) > 1:
        issues.append(('ERR', f'同帧袍色冲突 {sorted(cols)}——模型必崩一个'))

    # 段落重复（注入脚本串帧/叠行最常见后果）
    lines = [l.strip() for l in txt.split('\n') if len(l.strip()) > 30]
    dup = [k for k, v in Counter(lines).items() if v > 1]
    if dup:
        issues.append(('ERR', f'段落重复 {len(dup)} 处，例：「{dup[0][:40]}…」'))

    # 多人同框却未分段
    if re.search(r'三个人|两人|三人同框|两个人', txt) and not re.search(r'[①②③]', txt):
        issues.append(('WARN', '多人同框建议每人各写一段（①②③），否则几张脸长成一张'))

    # 有王绩/诗人但缺袍色或面容关键项（跨帧一致性的命门）
    if re.search(r'王绩|李白|杜甫|诗人|文士', txt):
        miss = [k for k in ('袍', '幞头|帽|巾') if not re.search(k, txt)]
        if miss:
            issues.append(('ERR', f'有人物但缺关键项：{miss}——漏写模型会自己编，跨帧不像同一人'))

    return sid, n, issues


if __name__ == '__main__':
    d = sys.argv[1] if len(sys.argv) > 1 else '.'
    strict = '--strict' in sys.argv
    files = sorted(glob.glob(os.path.join(d, 'f*-prompt.txt'))
                or glob.glob(os.path.join(d, 'p[0-9]*.txt')) + glob.glob(os.path.join(d, 'cover.txt')))
    if not files:
        print(f'  没找到 f*-prompt.txt（{d}）'); sys.exit(1)
    bad = 0
    for f in files:
        sid, n, issues = check(f, strict)
        errs = [i for i in issues if i[0] == 'ERR']
        warns = [i for i in issues if i[0] == 'WARN']
        tag = '✗' if errs else ('⚠' if warns else '✓')
        print(f"  {tag} {sid}  {n} 字")
        for lv, msg in issues:
            print(f"      [{lv}] {msg}")
        bad += bool(errs)
    print(f"\n  共 {len(files)} 份，{bad} 份有硬伤")
    sys.exit(1 if bad else 0)
