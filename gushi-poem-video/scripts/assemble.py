#!/usr/bin/env python3
"""一条命令合成：画面叠化 + 三层音频（视频音效 ducking / 环境声 / 旁白）+ 响度归一。

  python3 assemble.py --pic title.png:4500 vid/v1.mp4 vid/v2.mp4 vid/v3.mp4 vid/v4.mp4 full.png:4000 \
      --narr n0.m4a:500 n1.m4a:4700 n2.m4a:11800 n3.m4a:15900 n4.m4a:20000 \
      --amb amb.mp3 --amb-vol 0.62 --sfx-vol 0.30 --out build/成片.mp4

要点：
  · xfade 输出总长 = 最后 offset + 末段时长，不是相加 → 段长要反推
  · 每个进 xfade 的分支都要 settb=1/24，否则报 timebase do not match
  · 字幕在溶解【中点】硬切，不做淡入淡出
  · duck 包络用键值对插值生成，assert 括号平衡（手写嵌套 if 出错只报 Invalid chars ')'）
"""
import argparse, json, os, re, subprocess


def dur(f):
    o = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                        '-of', 'csv=p=0', f], capture_output=True, text=True).stdout.strip()
    try: return float(o)
    except Exception: return None


def has_audio(f):
    """i2v 出的视频（seedance 等）常无音轨，直接取 [i:a] 会让 ffmpeg 报
    'Stream map ... matches no streams'。取音频前先探一次。"""
    o = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'a',
                        '-show_entries', 'stream=index', '-of', 'csv=p=0', f],
                       capture_output=True, text=True).stdout.strip()
    return bool(o)


def env(keys):
    """键值对 → 分段线性插值的 ffmpeg 表达式"""
    def seg(i):
        t0, v0 = keys[i]; t1, v1 = keys[i + 1]
        return f'{v0}' if abs(v1 - v0) < 1e-6 else \
            f'{v0}+({round(v1-v0,4)})*(t-{t0})/{round(t1-t0,4)}'
    e = seg(len(keys) - 2)
    for i in range(len(keys) - 3, -1, -1):
        e = f'if(lt(t,{keys[i+1][0]}),{seg(i)},{e})'
    return f'if(lt(t,{keys[0][0]}),{keys[0][1]},{e})'


def parse(spec):
    if ':' in spec and not spec.endswith(('.mp4', '.png', '.jpg', '.m4a', '.mp3')):
        p, v = spec.rsplit(':', 1)
        return p, float(v) / 1000
    return spec, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pic', nargs='+', required=True)
    ap.add_argument('--narr', nargs='+', required=True)
    ap.add_argument('--amb'); ap.add_argument('--amb-vol', type=float, default=0.62)
    ap.add_argument('--amb-fade', type=float, default=3.0,
                    help='声床结尾淡出时长；环境声要带进尾帧卡时压到 0.5–1（2026-12-24《夜雨寄北》）')
    ap.add_argument('--sfx-vol', type=float, default=0.30, help='旁白期间视频音效的系数')
    ap.add_argument('--sfx-hi', type=float, default=0.85, help='旁白间隙视频音效的系数')
    ap.add_argument('--trans', type=float, default=0.4)
    ap.add_argument('--fps', type=int, default=24)
    ap.add_argument('--kb', nargs='*', default=[],
                    help="每段的运动：in 推 / out 拉 / panL panR 横移 / none 静止。"
                         "顺序同 --pic。不给就是全 none。"
                         "⚠ 烤了字的图（封面、尾帧）必须给 none——zoompan 会重采样文字成毛边")
    ap.add_argument('--layer', nargs='*', default=[],
                    help="字幕透明层 file@起:止（秒），可多个。"
                         "叠在 xfade 之后、format 之前——即推拉与溶解都算完再上字，"
                         "字幕不会被溶解带偏。例：layers/s1.png@2.85:5.34")
    ap.add_argument('--out', default='build/成片.mp4')
    ap.add_argument('--audio-only', action='store_true',
                    help='只出混音 m4a（HyperFrames 路线：画面交浏览器渲染，音频仍用同一套 ducking+loudnorm）')
    ap.add_argument('--verify', action='store_true',
                    help='合成前后自动验收（2026-12-26 酬乐天叠字教训）：'
                         '①同前缀字幕层窗口不得重叠（q* 与 q*、c* 与 c* 各自互斥；'
                         '不同类如诗柱×字幕卡可共存）②旁白窗不得超出总长 '
                         '③产物时长 vs 计划 ±0.15s ④逐旁白窗 volumedetect 断言有声音。')
    ap.add_argument('--draft', action='store_true',
                    help='快速迭代档：推拉不做 3× 上采样（1× 直接 zoompan），快一个数量级。'
                         '验排期/字幕/颜色用 draft，**全片正式档只跑一次**。')
    a = ap.parse_args()

    pics = [parse(p) for p in a.pic]
    nars = [parse(p) for p in a.narr]
    LEN = [p[1] if p[1] else (dur(p[0]) or 4.0) for p in pics]
    T = a.trans
    offs, cum = [], LEN[0]
    for i in range(1, len(LEN)):
        offs.append(round(cum - T, 3)); cum = offs[-1] + LEN[i]
    TOTAL = round(cum, 2)
    NW = [(s, round(s + (dur(f) or 0), 3)) for f, s in nars]
    print(f"  offset {offs}\n  段长   {[round(x,2) for x in LEN]}\n  成片   {TOTAL} s")

    if a.verify:
        groups = {}
        for spec in a.layer:
            f, span = spec.rsplit('@', 1)
            st, en = (float(x) for x in span.split(':'))
            g = re.match(r'[A-Za-z]+', os.path.basename(f))
            key = g.group(0).lower() if g else os.path.basename(f)
            groups.setdefault(key, []).append((st, en, os.path.basename(f)))
        for key, ws in groups.items():
            ws.sort()
            for (s1, e1, n1), (s2, e2, n2) in zip(ws, ws[1:]):
                if s2 < e1 - 0.01:
                    raise SystemExit(f"  ✗ verify: 同类层 {n1}({s1}–{e1}) 与 {n2}({s2}–{e2}) 窗口重叠——"
                                     f"同位置两层会同屏叠字（酬乐天 q2/q3 事故同款）")
        for s, e in NW:
            if e > TOTAL + 0.3:
                raise SystemExit(f"  ✗ verify: 旁白窗 {s}–{e} 超出成片总长 {TOTAL}")
        print(f"  verify · 排期断言 ✓（{len(groups)} 组层窗互斥、{len(NW)} 旁白窗在界内）")

    if a.audio_only:
        audio_only(pics, nars, LEN, offs, TOTAL, NW, a)
        return

    ins, fl = [], []
    for i, (p, _) in enumerate(pics):
        kbv = a.kb[i] if i < len(a.kb) else 'none'
        mode, _, amp_ov = kbv.partition(':')   # 支持 out:0.10 显式幅度（标题屏定稿 1.10→1.00，
        amp_ov = amp_ov or None                # 不受段长公式钳制，2026-12-22《独坐敬亭山》补）
        # ⚠ 推拉段只能喂【一帧】：若用 -loop 1 -t 喂 72 帧，
        #   zoompan d=72 会对每帧再产 72 帧 → 72×72，3 秒段变成 218 秒。
        if mode != 'none' and dur(p) is None:
            ins += ['-i', p]
        elif dur(p) is None:
            ins += ['-loop', '1', '-framerate', str(a.fps), '-t', f'{LEN[i]:.3f}', '-i', p]
        else:
            ins += ['-i', p]
        if mode == 'none' or dur(p) is not None:
            fl.append(f'[{i}:v]scale=1080:1920:flags=lanczos,setsar=1,'
                      f'fps={a.fps},settb=1/{a.fps}[p{i}]')
        else:
            # 幅度按段长给（技能：3.4s→0.04–0.05，7.7s→0.08）
            amp = float(amp_ov) if amp_ov else round(min(0.09, max(0.03, 0.045 * LEN[i] / 3.4)), 4)
            n = max(2, int(round(LEN[i] * a.fps)))
            step = round(amp / (n - 1), 6)          # 步长铺满整段，别早早被钳住
            cx = "iw/2-(iw/zoom/2)"
            cy = "ih/2-(ih/zoom/2)"
            if mode == 'in':
                z, x, y = f"min(1+{step}*on,{1+amp})", cx, cy
            elif mode == 'out':                     # 递减必须用 max，min 会把 z 钉死
                z, x, y = f"max({1+amp}-{step}*on,1)", cx, cy
            elif mode == 'panL':
                z, x, y = f"{1+amp}", f"(iw-iw/zoom)*(1-on/{n-1})", cy
            elif mode == 'panR':
                z, x, y = f"{1+amp}", f"(iw-iw/zoom)*on/{n-1}", cy
            else:
                raise SystemExit(f"  ✗ --kb 不认 '{mode}'（可用 in/out/panL/panR/none）")
            if a.draft:
                # 草稿：1× 直接 zoompan，位移有取整顿挫，但看排期/叠层足够。
                # ⚠ d 必须是 n（段帧数）：移动段喂的是【单帧】输入（无 -loop），
                # 照 build_video.py 的 d=1 写这里每段只出 1 帧，xfade 链长塌掉，
                # 成片从第二段起全是最后一帧的残影（2026-12-18 实测踩过）。
                fl.append(f"[{i}:v]scale=1080:1920:flags=bicubic,"
                          f"zoompan=z='{z}':x='{x}':y='{y}':d={n}:s=1080x1920:fps={a.fps},"
                          f"setsar=1,settb=1/{a.fps}[p{i}]")
            else:
                # 3× 上采样消顿挫：1080 直接 zoompan 位移标准差 0.56，3× 后 0.16
                fl.append(f"[{i}:v]scale=3240:5760:flags=lanczos,"
                          f"zoompan=z='{z}':x='{x}':y='{y}':d={n}:s=2160x3840:fps={a.fps},"
                          f"scale=1080:1920:flags=lanczos,setsar=1,settb=1/{a.fps}[p{i}]")
    for i in range(len(offs)):
        src = f'p{i}' if i == 0 else f'x{i}'
        dst = f'x{i+1}' if i < len(offs) - 1 else 'vb'
        fl.append(f'[{src}][p{i+1}]xfade=transition=fade:duration={T}:offset={offs[i]}[{dst}]')
    # ── 字幕透明叠层：必须在 xfade 全链之后，否则叠化会把字一起溶解 ──
    cur = 'vb'
    for j, spec in enumerate(a.layer):
        f, span = spec.rsplit('@', 1)
        st, en = span.split(':')
        if float(st) > 600 or float(en) > 600:
            raise SystemExit(f"  ✗ --layer {spec}：时间单位是【秒】不是毫秒！"
                             f"（--narr 才是毫秒）传秒值，或写 @{float(st)/1000:.2f}:{float(en)/1000:.2f}")
        ins += ['-loop', '1', '-framerate', str(a.fps), '-t', f'{TOTAL:.3f}', '-i', f]
        idx = ins.count('-i') - 1
        nxt = f'ly{j}'
        fl.append(f"[{cur}][{idx}:v]overlay=0:0:"
                  f"enable='between(t,{st},{en})'[{nxt}]")
        cur = nxt
    fl.append(f'[{cur}]format=yuv420p[vout]')

    n_pic = len(pics); n_vid = len([p for p in pics if dur(p[0])])
    vi = 0; shift = 0
    for i, (p, _) in enumerate(pics):
        if dur(p) is None or not has_audio(p): continue   # 无声视频段跳过，交给静音源兜底
        st = offs[i - 1] if i >= 1 else 0.0
        fl.append(f'[{i}:a]atrim=0:{LEN[i]:.3f},asetpts=PTS-STARTPTS,aresample=44100,'
                  f'adelay={int(st*1000)}|{int(st*1000)}[sv{vi}]')
        vi += 1
    if vi == 0:
        # 纯图片序列（技能说的「不花积分也能做」那条路）没有任何音轨，
        # amix=inputs=0 会直接报错。补一条静音源，保持图形状不变。
        ins += ['-f', 'lavfi', '-t', f'{TOTAL:.3f}', '-i', 'anullsrc=r=44100:cl=stereo']
        sil = len([x for x in ins if x == '-i']) - 1
        fl.append(f'[{sil}:a]atrim=0:{TOTAL:.3f},asetpts=PTS-STARTPTS[sv0]')
        vi = 1
        shift = 1          # 占掉一个输入位，后面 amb/narr 的索引要跟着挪
    K = [(0.0, a.sfx_hi)]
    for s, e in NW:
        K += [(round(max(s-0.25, 0), 3), a.sfx_hi), (round(s, 3), a.sfx_vol),
              (round(e, 3), a.sfx_vol), (round(min(e+0.25, TOTAL), 3), a.sfx_hi)]
    K = sorted(set([x for x in K if x[0] <= TOTAL]))
    if K[0][0] > 0: K = [(0.0, a.sfx_hi)] + K
    if K[-1][0] < TOTAL: K = K + [(TOTAL, a.sfx_hi)]
    expr = env(K)
    assert expr.count('(') == expr.count(')'), 'duck 包络括号不平衡'
    fl.append(''.join(f'[sv{j}]' for j in range(vi)) +
              f'amix=inputs={vi}:duration=longest:normalize=0,volume=eval=frame:volume=\'{expr}\','
              f'afade=t=out:st={TOTAL-1.2:.3f}:d=1.2[sfx]')
    # 注意：--layer 的输入是在 xfade 段就插进来的，占了 pics 之后的号，
    # 这里必须把它算进去，否则 ai 会指到字幕层（只有视频流）→ ffmpeg 报 ':a'。
    ai = n_pic + len(a.layer) + shift   # 视频段音频就在 [i:a]，不占额外输入索引；shift 见上面静音源
    if a.amb:
        ins += ['-i', a.amb]
        fl.append(f'[{ai}:a]atrim=0:{TOTAL},asetpts=PTS-STARTPTS,volume={a.amb_vol},'
                  f'afade=t=in:st=0:d=2.0,afade=t=out:st={TOTAL-a.amb_fade:.3f}:d={a.amb_fade}[amb]')
        ai += 1
    base = ai
    for j, (f, s) in enumerate(nars):
        ins += ['-i', f]
        fl.append(f'[{base+j}:a]aresample=44100,adelay={int(s*1000)}|{int(s*1000)}[n{j}]')
    chain = '[sfx]' + ('[amb]' if a.amb else '') + ''.join(f'[n{j}]' for j in range(len(nars)))
    n_in = 1 + (1 if a.amb else 0) + len(nars)
    fl.append(f'{chain}amix=inputs={n_in}:duration=longest:normalize=0,'
              # ⚠ 尾帧卡是静态图无音轨，amix duration=longest 只到最后一个有声段，
              #   atrim 不会往外扩 → 音频轨比视频短。apad 补静音到满时长再裁。
              f'apad,atrim=0:{TOTAL},loudnorm=I=-16:TP=-2:LRA=11[aout]')
    for f, s in nars: pass

    os.makedirs(os.path.dirname(a.out) or '.', exist_ok=True)
    if os.path.exists(a.out): os.remove(a.out)
    r = subprocess.run(['ffmpeg', '-y', '-v', 'error', *ins, '-filter_complex', ';'.join(fl),
                        '-map', '[vout]', '-map', '[aout]', '-c:v', 'libx264', '-crf', '18',
                        '-preset', 'medium', '-c:a', 'aac', '-b:a', '192k',
                        '-pix_fmt', 'yuv420p', '-movflags', '+faststart', a.out],
                       capture_output=True, text=True)
    print('  stderr:', r.stderr[:400] or '（无）')
    if os.path.exists(a.out):
        print(f"  ✓ {a.out}  {dur(a.out):.2f} s  {os.path.getsize(a.out)/1048576:.1f} MB")
        if a.verify:
            d = dur(a.out)
            flag = '✓' if abs(d - TOTAL) <= 0.15 else '✗ 偏差>0.15s（-shortest 切尾？）'
            print(f"  verify · 时长 {d:.2f}s vs 计划 {TOTAL}s {flag}")
            bad = []
            for k, (s, e) in enumerate(NW):
                t0, t1 = s + 0.05, min(e - 0.05, s + 1.2)
                if t1 <= t0:
                    continue
                r2 = subprocess.run(['ffmpeg', '-nostdin', '-ss', str(t0), '-t', str(t1 - t0),
                                     '-i', a.out, '-vn', '-af', 'volumedetect', '-f', 'null', '-'],
                                    capture_output=True, text=True)
                m = re.search(r'mean_volume: ([-\d.]+) dB', r2.stderr)
                v = float(m.group(1)) if m else -91.0
                if v < -22:
                    bad.append((k, s, round(v, 1)))
            print('  verify · 旁白窗 ' + ('全部有声 ✓' if not bad else f'✗ 无声窗 {bad}'))
    json.dump({'offs': offs, 'total': TOTAL, 'narr_windows': NW},
              open(os.path.join(os.path.dirname(a.out) or '.', 'timeline.json'), 'w'),
              ensure_ascii=False, indent=1)


def audio_only(pics, nars, LEN, offs, TOTAL, NW, a):
    """只出混音（m4a）。与视频路同一套：视频音效 ducking → 环境声 → 旁白 → loudnorm。
    与 main() 的音频链等价，但没有 --layer 输入、没有画面 filtergraph。"""
    ins, fl = [], []
    for p, _ in pics:
        ins += ['-i', p]
    n_pic = len(pics)
    vi = 0
    for i, (p, _) in enumerate(pics):
        if dur(p) is None or not has_audio(p):
            continue
        st = offs[i - 1] if i >= 1 else 0.0
        fl.append(f'[{i}:a]atrim=0:{LEN[i]:.3f},asetpts=PTS-STARTPTS,aresample=44100,'
                  f'adelay={int(st * 1000)}|{int(st * 1000)}[sv{vi}]')
        vi += 1
    shift = 0
    if vi == 0:
        ins += ['-f', 'lavfi', '-t', f'{TOTAL:.3f}', '-i', 'anullsrc=r=44100:cl=stereo']
        sil = len([x for x in ins if x == '-i']) - 1
        fl.append(f'[{sil}:a]atrim=0:{TOTAL:.3f},asetpts=PTS-STARTPTS[sv0]')
        vi = 1
        shift = 1
    K = [(0.0, a.sfx_hi)]
    for s, e in NW:
        K += [(round(max(s - 0.25, 0), 3), a.sfx_hi), (round(s, 3), a.sfx_vol),
              (round(e, 3), a.sfx_vol), (round(min(e + 0.25, TOTAL), 3), a.sfx_hi)]
    K = sorted(set([x for x in K if x[0] <= TOTAL]))
    if K[0][0] > 0:
        K = [(0.0, a.sfx_hi)] + K
    if K[-1][0] < TOTAL:
        K = K + [(TOTAL, a.sfx_hi)]
    expr = env(K)
    assert expr.count('(') == expr.count(')'), 'duck 包络括号不平衡'
    fl.append(''.join(f'[sv{j}]' for j in range(vi)) +
              f'amix=inputs={vi}:duration=longest:normalize=0,volume=eval=frame:volume=\'{expr}\','
              f'afade=t=out:st={TOTAL - 1.2:.3f}:d=1.2[sfx]')
    ai = n_pic + shift
    if a.amb:
        ins += ['-i', a.amb]
        fl.append(f'[{ai}:a]atrim=0:{TOTAL},asetpts=PTS-STARTPTS,volume={a.amb_vol},'
                  f'afade=t=in:st=0:d=2.0,afade=t=out:st={TOTAL - a.amb_fade:.3f}:d={a.amb_fade}[amb]')
        ai += 1
    for j, (f, s) in enumerate(nars):
        ins += ['-i', f]
        fl.append(f'[{ai + j}:a]aresample=44100,adelay={int(s * 1000)}|{int(s * 1000)}[n{j}]')
    chain = '[sfx]' + ('[amb]' if a.amb else '') + ''.join(f'[n{j}]' for j in range(len(nars)))
    n_in = 1 + (1 if a.amb else 0) + len(nars)
    fl.append(f'{chain}amix=inputs={n_in}:duration=longest:normalize=0,'
              f'apad,atrim=0:{TOTAL},loudnorm=I=-16:TP=-2:LRA=11[aout]')

    os.makedirs(os.path.dirname(a.out) or '.', exist_ok=True)
    if os.path.exists(a.out):
        os.remove(a.out)
    r = subprocess.run(['ffmpeg', '-y', '-v', 'error', *ins, '-filter_complex', ';'.join(fl),
                        '-map', '[aout]', '-vn', '-c:a', 'aac', '-b:a', '192k', a.out],
                       capture_output=True, text=True)
    print('  stderr:', r.stderr[:400] or '（无）')
    if os.path.exists(a.out):
        print(f"  ✓ {a.out}  {dur(a.out):.2f} s  {os.path.getsize(a.out) / 1048576:.1f} MB")


if __name__ == '__main__':
    main()
