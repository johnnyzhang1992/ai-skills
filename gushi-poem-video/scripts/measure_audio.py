#!/usr/bin/env python3
"""旁白体检：时长 / 每字 / 电平 / 句界。

  python3 measure_audio.py 旁白1.m4a 旁白2.m4a ... --text 山一程水一程 夜深千帐灯
  python3 measure_audio.py amb.mp3 --gap 4.80,0.50      # 单量环境声某处

⚠ 三条判据都踩过坑：
  ① 切句界要看**静音本身有多宽**（b-a>=0.35），
     不是「上一段静音结束→本段开始」（那量的是语音时长，0.06 秒换气会被当句界）。
  ② 量环境声电平要**单独量那条轨**，不能在混音里量（旁白 −15 盖着，永远读 −15）；
     也别在片尾量（那里在淡出，读出 −41～−50 是假的）。
  ③ 亮度用 L 通道直方图加权，不是 ImageStat.mean[0]（那是 R 通道，低 6–9 点）。
"""
import argparse, os, re, subprocess


def dur(f):
    return float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                                 '-of', 'csv=p=0', f], capture_output=True, text=True).stdout)


def levels(f, ss=None, t=None):
    c = ['ffmpeg', '-hide_banner']
    if ss is not None: c += ['-ss', str(ss), '-t', str(t)]
    c += ['-i', f, '-af', 'volumedetect', '-f', 'null', '-']
    e = subprocess.run(c, capture_output=True, text=True).stderr
    g = lambda k: (float(re.search(k + r': ([-\d.]+)', e).group(1)) if re.search(k + r': ([-\d.]+)', e) else None)
    return g('mean_volume'), g('max_volume')


def silences(f, noise=-38, d=0.12):
    e = subprocess.run(['ffmpeg', '-hide_banner', '-i', f, '-af',
                        f'silencedetect=noise={noise}dB:d={d}', '-f', 'null', '-'],
                       capture_output=True, text=True).stderr
    return ([float(x) for x in re.findall(r'silence_start: ([\d.]+)', e)],
            [float(x) for x in re.findall(r'silence_end: ([\d.]+)', e)])


def cuts(f, min_gap=0.35, min_speech=0.15):
    """句界：只看静音本身的宽度。返回 [(起,止), ...]"""
    D = dur(f); s0, s1 = silences(f)
    segs, prev = [], 0.0
    for a, b in zip(s0, s1):
        if b - a >= min_gap:                      # ← 关键：b-a，不是 a-prev
            if a - prev >= min_speech: segs.append((round(prev, 2), round(a, 2)))
            prev = b
    if D - prev >= min_speech: segs.append((round(prev, 2), round(D, 2)))
    return D, segs


def trim_edges(f, head_cut=0.06, tail_look=1.2):
    """量首尾静音，供剪掉用"""
    D = dur(f); s0, s1 = silences(f)
    a = s1[0] if (s0 and s0[0] < head_cut) else 0.0
    b = (D - s0[-1]) if (s0 and s0[-1] > D - tail_look) else 0.0
    return a, b, max(D - a - b, 0.3)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('files', nargs='+')
    ap.add_argument('--text', nargs='*', help='每段对应的文字，用于算每字时长')
    ap.add_argument('--gap', help='单量某处电平，格式 起点,时长')
    a = ap.parse_args()
    if a.gap:
        ss, t = [float(x) for x in a.gap.split(',')]
        m, x = levels(a.files[0], ss, t)
        print(f"  {a.files[0]}  在 {ss}+{t}s 处：mean {m} / max {x} dB")
        raise SystemExit
    per = []
    print(f"{'文件':<26}{'素材':>7}{'净语音':>8}{'每字':>7}{'mean':>7}{'max':>7}")
    print('-' * 64)
    for i, f in enumerate(a.files):
        if not os.path.exists(f): print(f"  ! 缺 {f}"); continue
        D, segs = cuts(f)
        head, tail, vo = trim_edges(f)
        m, x = levels(f, head, vo)
        n = len(a.text[i]) if a.text and i < len(a.text) else None
        p = vo / n if n else None
        if p: per.append(p)
        print(f"  {os.path.basename(f)[:24]:<24}{D:>7.2f}{vo:>8.2f}"
              f"{('%.3f' % p) if p else '—':>7}{m:>7.1f}{x:>7.1f}")
    print('-' * 64)
    print(f"  段数（按静音宽度≥0.35s 切）：{[len(cuts(f)[1]) for f in a.files if os.path.exists(f)]}")
    if per:
        print(f"  每字时长 min {min(per):.3f} max {max(per):.3f} 极差 {max(per)-min(per):.3f}"
              f"  {'✓' if round(max(per)-min(per),3)<=0.05 else '✗ 超 0.05，需 atempo 对齐或改用时间码生成'}")
    print("\n  诗词朗读每字参考 0.32–0.46；散文解说约 0.27（0.85 倍速后）")
    print("  电平判据 mean −15 / max ≥−4")
