#!/usr/bin/env python3
"""播客稿 → 送 TTS 文本。屏幕字不动，只改送稿那一份。

  python3 tts_prep.py 播客稿.md [--model seedtts3]

产出：
  播客稿-tts.txt    送稿文本
  播客稿-对照.md    改了什么、为什么
并在 stdout 报长度是否超模型上限、时长估算。
"""
import argparse, os, re, sys

# 年份读法：705 → 七百零五（TTS 读裸数字不稳定）
CN = '零一二三四五六七八九'


def cn_year(y):
    s = str(y)
    if len(s) != 3:
        return s
    h, t, o = (int(c) for c in s)
    out = f'{CN[h]}百'
    if t == 0 and o == 0:
        return out + '整'
    if t == 0:
        return out + '零' + CN[o]
    out += CN[t] + '十'
    return out + ('' if o == 0 else CN[o])


def cn_age(m):
    a = int(m.group(1))
    if a < 10:
        return CN[a] + '岁'
    if a == 10:
        return '十岁'
    if a < 20:
        return '十' + CN[a - 10] + '岁'
    t, r = divmod(a, 10)
    return CN[t] + '十' + ('' if r == 0 else CN[r]) + '岁'


# 多音字／生僻字：画面与发布文案用原字，送稿用同音字
POLY = [
    ('将进酒', '枪进酒', '「将」此处读 qiāng，易读 jiāng'),
    ('赐金放还', '赐金放环', '「还」此处读 huán，易读 hái'),
    ('万重山', '万崇山', '「重」此处读 chóng，易读 zhòng'),
    ('诗人传', '诗人撰', '「传」此处读 zhuàn，易读 chuán'),
    ('谪仙人', '哲仙人', '「谪」生僻'),
    ('许圉师', '许宇师', '「圉」生僻'),
    ('颍阳', '影阳', '「颍」生僻'),
    ('长流夜郎', '常流夜郎', '「长」此处读 cháng，易读 zhǎng'),
    ('天台', '天胎', '「台」此处读 tāi'),
    # ── 杜甫期新增 ──
    ('鄜州', '夫州', '「鄜」读 fū，生僻'),
    ('羌村', '枪村', '「羌」读 qiāng，易读错'),
    ('房琯', '房管', '「琯」读 guǎn，生僻'),
    ('妻孥', '妻奴', '「孥」读 nú，生僻'),
    ('冷炙', '冷至', '「炙」读 zhì，易读 jiǔ'),
    ('石壕', '石豪', '「壕」读 háo'),
    ('浣花溪', '缓花溪', '「浣」读 huǎn，易读 wán'),
    ('夔州', '奎州', '「夔」读 kuí，生僻'),
    ('耒阳', '磊阳', '「耒」读 lěi，生僻'),
    ('东南坼', '东南撤', '「坼」读 chè，生僻'),
    ('胄曹', '宙曹', '「胄」读 zhòu，易读 wèi'),
    ('邺城', '业城', '「邺」读 yè，生僻'),
    ('华州', '话州', '「华」此处作地名读 huà，易读 huá'),
    ('啖牛肉', '淡牛肉', '「啖」读 dàn'),
    ('旅殡', '旅引', '「殡」读 bìn，避免读错'),
    ('单于', '蝉于', '「单」此处读 chán'),
]

LIMIT = {  # 模型 → prompt 上限（2026-12-16 model ls 实测）
    'seedtts3': 10000, 'minimax_speech_2.8_hd': 10000, 'minimax_speech_2.6_hd': 10000,
    'seed_audio_v1': 3000, 'seed_audio_v1_5': 300, 'legacy_tts': 300,
}
# 语速随文本长度变（seedtts3＋雄厚配音，原始未变速实测）：
#   420 字 → 0.259   274–281 字 → 0.271–0.275   3255 字 → 0.237
# 播客稿都是 3000 字级，用 0.24；短稿另算。别再用 0.32——那是"套完 0.85 的短稿"值，
# 拿它估播客会偏高近 40%（估 17.4 分，实测 12:52）。
# ── 分词陷阱：字面连成一个高频词，但句法上应该切开 ──
# TTS 分词器可能按高频词切，念出来就错了。能安全全局替换的放这里，
# 其余只在报告里提示，因为改法要看上下文。
SEG_FIX = [
    ('翻译成人话', '换成大白话', '「成人」是高频词，易切成 翻译／成人／话'),
    ('译成人生', '译成这一句', '同上，「成人」抢切'),
]
# 只放「切错会改变意思」的；切错但意思不变的别放，噪音警告等于没有警告
SEG_WARN = ['研究生命', '但要是', '无研究生']


def rate_for(nchar):
    if nchar >= 2000: return 0.245   # 李白 v4 实测 3265 字 → 13:21（0.95x）
    if nchar >= 800:  return 0.255
    return 0.275


def strip_md(t):
    """把稿面转成可念的连续文本。

    ⚠ 章节小标题必须**整行删掉**，不能只去掉 `##`。
      播客稿的章节行是「## 一　他最想干的不是写诗」，
      只去 ## 会留下「一　他最想干的不是写诗」——TTS 会原样念出来，
      听众听到的是"一 他最想干的不是写诗"，非常尴尬。
      标题是给剪辑和章节表用的，不进音频。
    """
    CN = '一二三四五六七八九十'
    out = []
    for ln in t.split('\n'):
        raw = ln.strip()
        m = re.match(r'^#{1,6}\s*(.*)$', raw)
        if m:
            body = m.group(1).strip()
            # 「一　标题」「一、标题」「1 标题」「第X章」——整行是章节行，丢
            if re.match(rf'^[{CN}]+[\s　、．.·]+\S', body) or re.match(r'^\d+[\s.、]+\S', body) \
               or re.match(r'^第[{CN}\d]+[章节期]', body):
                continue
            continue                      # 任何 # 行都不进音频
        if not raw:
            out.append('')
            continue
        if re.match(r'^>{1,6}\s', raw) or raw.startswith('>'):
            continue                      # 引用块多是写稿备注
        if raw.startswith('```') or set(raw) <= set('-— '):
            continue                      # 代码围栏与分隔线
        if re.match(rf'^[{CN}]+[\s　、．.·]+\S', raw) or re.match(r'^\d+[\s.、]+\S', raw):
            continue                      # 没带 # 的裸章节行也丢
        x = raw
        x = re.sub(r'\*\*|__|`', '', x)
        x = re.sub(r'^[-*]\s+', '', x)
        x = re.sub(r'^>\s?', '', x)
        out.append(x)
    return '\n'.join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src')
    ap.add_argument('--model', default='seedtts3')
    ap.add_argument('--sub', action='append', default=[],
                    help="本期专用替换「原:送稿」，如 --sub 春朝:春昭。"
                         "2026-12-25 刘禹锡期加：多音字表是全局的，"
                         "「春朝zhāo」「玄都观guàn」「唱和hè」这类只在特定诗题出现的读音，"
                         "进全局表会误伤别期，用本参数逐期声明。")
    a = ap.parse_args()
    raw = open(a.src, encoding='utf-8').read()
    txt = strip_md(raw)
    chg = []

    # 0) 本期专用替换（--sub 原:送稿）
    for pair in a.sub:
        if ':' not in pair:
            continue
        o, r = pair.split(':', 1)
        if o in txt:
            chg.append((o, r, '--sub 本期声明'))
            txt = txt.replace(o, r)

    # 0.5) 破折号（2026-12-26 刘禹锡期：视频旁白修了、播客送稿漏了 24 处）
    #      TTS 对「——」处理不稳（吞掉或乱停）。行中→逗号；行首→删（前句自有句末标点）。
    n_dash = txt.count('——')
    if n_dash:
        lines = txt.split('\n')
        out2 = []
        for ln in lines:
            if ln.strip().startswith('——'):
                ln = ln.replace('——', '', 1)
            ln = ln.replace('——', '，')
            out2.append(ln)
        txt = '\n'.join(out2)
        chg.append(('——', '，/删（行首）', f'破折号 TTS 处理不稳，{n_dash} 处'))

    # 1) 年份：4 位或 3 位数字后跟「年」
    def year_sub(m):
        y = m.group(1)
        r = (f'公元{cn_year(int(y))}年' if len(y) == 3 else f'公元{y}年')
        chg.append((m.group(0), r, '年份裸数字读法不稳'))
        return r
    def year_sub2(m):
        y = m.group(2)
        if len(y) != 3:
            return m.group(0)
        r = f'公元{cn_year(int(y))}年'
        chg.append((m.group(0), r, '年份裸数字读法不稳'))
        return r
    txt = re.sub(r'(公元)?\s*(\d{3,4})\s*年', year_sub2, txt)
    # ⚠ 年份会被转成「公元七百六十八年」，转换后查不到——必须在稿面数。
    # 规则：裸年份 ≤ 每三年一次。密度过高说明在念年表，不是讲故事。
    nyear = len([c for c in chg if c[1].startswith('公元')])

    # 2) 年龄
    def age_sub(m):
        r = cn_age(m)
        chg.append((m.group(0), r, '数字年龄'))
        return r
    txt = re.sub(r'(\d{1,2})\s*岁', age_sub, txt)

    # 3) 「N 位／首／句」等计数
    def num_sub(m):
        n = int(m.group(1))
        if n <= 10:
            w = CN[n]
        elif n == 100:
            w = '一百'
        elif n < 100:
            t, r = divmod(n, 10); w = CN[t] + '十' + ('' if r == 0 else CN[r])
        else:
            w = str(n)
        chg.append((m.group(0), w + m.group(2), '计数数字'))
        return w + m.group(2)
    txt = re.sub(r'\b(\d{1,3})\s*(位|首|句|期|年|个)', num_sub, txt)

    # 4) 多音字
    for src, dst, why in SEG_FIX:
        if src in txt:
            txt = txt.replace(src, dst)
            chg.append((src, dst, '分词陷阱：' + why))
    for w in SEG_WARN:
        if w in txt:
            print(f"  △ 分词风险「{w}」—— 请人工判断是否改写")
    for src, dst, why in POLY:
        if src in txt:
            n = txt.count(src)
            txt = txt.replace(src, dst)
            chg.append((f'{src}×{n}', f'{dst}×{n}', why))

    # 5) 舞台提示 TTS 念不出来，删掉
    for pat, why in [(r'（[^）]{0,12}）', '删括号舞台提示'), (r'\(停顿\)|\(笑\)', '删舞台提示')]:
        hits = re.findall(pat, txt)
        if hits:
            txt = re.sub(pat, '', txt)
            chg.append((str(hits[:4]), '(删)', why))

    base = os.path.splitext(a.src)[0]
    open(base + '-tts.txt', 'w', encoding='utf-8').write(txt)
    real = sum(1 for c in txt if c not in '，。？、；：「」《》（）·— \n')
    with open(base + '-对照.md', 'w', encoding='utf-8') as w:
        w.write(f"# {os.path.basename(base)} TTS 替换对照\n\n")
        w.write(f"稿面字符 {len(txt)} ｜ 实读 {real} 字 ｜ 估算 {real*rate_for(real)/60:.1f} 分钟\n\n")
        w.write("| 原 | 送稿 | 原因 |\n|---|---|---|\n")
        for x, y, z in chg:
            w.write(f"| {x} | {y} | {z} |\n")

    print(f"  ✓ {base}-tts.txt  {len(txt)} 字符（实读 {real} 字）")
    if nyear:
        dens = real / max(nyear, 1)
        print(f"  稿面裸年份 {nyear} 处 / {real} 字 = 每 {dens:.0f} 字一次  "
              f"{'✓' if dens >= 1100 else '⚠ 太密，像在念年表'}")
    else:
        print("  稿面裸年份 0 处 ✓")
    print(f"  ✓ {base}-对照.md  {len(chg)} 处替换")
    lim = LIMIT.get(a.model)
    if lim is None:
        print(f"  ⚠ 未知模型 {a.model}，上限请查：dreamina-canvas model ls --type audio")
    elif len(txt) > lim:
        ok = [m for m, v in LIMIT.items() if v >= len(txt)]
        print(f"  ✗ 超 {a.model} 上限 {lim}（现 {len(txt)}）→ 可换：{ok or '需拆段'}")
    else:
        print(f"  ✓ 在 {a.model} 上限 {lim} 之内")
    R = rate_for(real)
    print(f"  时长估算 {real*R/60:.1f} 分钟（{R} 秒/字，实测口径，不含段间留白）")
    print("  ⚠ 生成后务必实测：measure_audio.py，看每字是否 0.22–0.28（原始）、mean 是否 −15")


if __name__ == '__main__':
    main()
