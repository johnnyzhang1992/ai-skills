#!/usr/bin/env python3
"""播客 TTS 音频的噪声体检 + 修复。

背景（2026-12-22 李贺期，seedtts3 实测）：
  一段 637 秒的念白里，约 39% 的时段在停顿处有低频"咕嘟"声（用户原话：类似开水烧开）。
  它只出现在部分时段（6:50–7:45、8:10–9:05 各 55 秒最重），其余干净。
  **普通 FFT 降噪（afftdn nr=14）对它几乎无效**——因为它盯的是高频稳态噪声，
  而这个噪声是 <400Hz 的气泡声，只在停顿里冒出来。

  → 正确的修法：afftdn 更强 + **agate 门限**直接关掉停顿。
  → 检测法：取 800–5000Hz 中频带逐帧 RMS，在 5 秒窗里比 p20（底噪）与 p50（语音）：
      差 < 21 dB  = 有噪声；差 ≈ 25–30 dB = 干净。

用法：
    python3 audio_noise_check.py 播客念白.mp3             # 只体检
    python3 audio_noise_check.py 播客念白.mp3 --fix out.mp3  # 体检＋出一条修好的

不带 --fix 是 0 分本地操作（ffmpeg 而已）。
"""
import argparse, os, re, subprocess, sys, tempfile


def probe_dur(path):
    o = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                        '-of', 'csv=p=0', path], capture_output=True, text=True).stdout.strip()
    try:
        return float(o)
    except Exception:
        return 0.0


def frame_rms(path, af_chain):
    """把每帧 RMS 电平 dump 出来，返回 [(t, dB), ...]"""
    fd, tmp = tempfile.mkstemp(suffix='.txt'); os.close(fd)
    subprocess.run(['ffmpeg', '-hide_banner', '-v', 'error', '-i', path,
                    '-af', af_chain + ',astats=metadata=1:reset=1,'
                    'ametadata=print:key=lavfi.astats.Overall.RMS_level:file=' + tmp,
                    '-f', 'null', '-'], capture_output=True, text=True)
    out, t = [], 0.0
    for line in open(tmp, encoding='utf-8', errors='ignore'):
        m = re.search(r'pts_time:([\d.]+)', line)
        if m:
            t = float(m.group(1)); continue
        m = re.search(r'RMS_level=([^ ]+)', line)
        if m and m.group(1) != '-inf':
            try:
                out.append((t, float(m.group(1))))
            except ValueError:
                pass
    os.remove(tmp)
    return out


def analyse(path):
    """中频带（800–5000）逐帧 RMS → 每 5 秒窗 p20 / p50，返回 [(start, p20, p50), ...]"""
    rows = frame_rms(path, 'highpass=f=800,lowpass=f=5000')
    dur = probe_dur(path)
    out = []
    for s in range(0, int(dur) + 1, 5):
        vals = sorted(v for t, v in rows if s <= t < s + 5)
        if len(vals) < 20:
            continue
        n = len(vals)
        p20 = vals[int(n * 0.20)]
        p50 = vals[int(n * 0.50)]
        out.append((s, p20, p50))
    return out, dur


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('audio')
    ap.add_argument('--fix', default=None, help='修好输出到该路径')
    ap.add_argument('--gap', type=float, default=21.0,
                    help='底噪差阈值 dB（p20-p50 比这个更接近 0 就有噪声）。默认 21')
    a = ap.parse_args()

    rows, dur = analyse(a.audio)
    if not rows:
        sys.exit('  解析失败，没有拿到逐帧电平')

    # 判噪：p20 - p50 的绝对值 < gap → 有噪声（差越小越糟）
    noisy = []
    for s, p20, p50 in rows:
        d = p50 - p20          # 正数：底噪离语音有多远
        if d < a.gap:
            noisy.append((s, d))

    print(f'  时长 {dur:.1f}s ｜ 5 秒窗 {len(rows)} 个 ｜ 判据：底噪差 < {a.gap:g} dB 算脏')
    tot = len(noisy) * 5
    print(f'  底噪偏高的窗 {len(noisy)} 个 ≈ {tot}s（{tot/max(dur,1)*100:.0f}%）')
    for s, d in noisy:
        print(f'    {s//60:02d}:{s%60:02d}–{(s+5)//60:02d}:{(s+5)%60:02d}  底噪差 {d:.1f} dB')

    ok = [p50 - p20 for s, p20, p50 in rows if p50 - p20 >= a.gap]
    if ok:
        print(f'  干净窗典型底噪差 {sorted(ok)[len(ok)//2]:.1f} dB')
    else:
        print('  ⚠ 没有干净窗——整条都有底噪')

    if not noisy:
        print('  ✓ 没检出低频噪声，可以直出')
        return

    print('\n  建议处理链（把门限加进来；第一版只跑了 afftdn 的留不住这种咕嘟声）：')
    print('    highpass=f=70,afftdn=nr=24:nf=-20:tn=1,'
          'agate=threshold=0.04:ratio=3:attack=2:release=60,'
          'loudnorm=I=-16:TP=-1.5:LRA=11')

    if a.fix:
        chain = ('highpass=f=70,afftdn=nr=24:nf=-20:tn=1,'
                 'agate=threshold=0.04:ratio=3:attack=2:release=60,'
                 'loudnorm=I=-16:TP=-1.5:LRA=11')
        subprocess.run(['ffmpeg', '-hide_banner', '-v', 'error', '-y', '-i', a.audio,
                        '-af', chain, '-ar', '44100', '-b:a', '192k', a.fix], check=True)
        print(f'\n  ✓ 已写出 {a.fix}')
        rows2, _ = analyse(a.fix)
        bad2 = sum(1 for s, p20, p50 in rows2 if p50 - p20 < a.gap)
        print(f'  修后复测：底噪偏高的窗 {bad2}/{len(rows2)}（修前 {len(noisy)}/{len(rows)}）')


if __name__ == '__main__':
    main()
