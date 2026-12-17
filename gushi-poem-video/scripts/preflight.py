#!/usr/bin/env python3
"""合成前对账：三层时间戳核对。跑一次几秒，防的是"烘进图里的东西悄悄过期"。

用法：
    python3 preflight.py --project <canvasProjectId> .

三层检查（少一层就会漏，本脚本三层全查）：

  ① 节点 → 本地：画布上某帧被重新生成过，本地还是旧图。
     用户在画布顺手多点一下是常态，不重下就把旧图烘进封面和成片。
  ② 本地内部：cover/ 与 base/ 是否晚于它们引用的 frames/。
     封面、尾帧是烘进图里的，源图一换就过期。
  ③ 成片是否晚于所有输入。
"""
import os
import re
import sys
import json
import time
import glob
import subprocess

TOL = 60          # 秒；差这么多以内算同一时刻


def node_latest(pid, nid):
    try:
        out = subprocess.run(['dreamina-canvas', 'node', 'show', '--node-id', nid,
                              '--project-id', pid, '--format', 'json'],
                             capture_output=True, text=True, timeout=60).stdout
        d = json.loads(out)
        res = d['data']['nodes'][0]['node'].get('resources') or []
        return max((r['createdAt'] / 1000 for r in res), default=0)
    except Exception as e:
        return None


def main():
    d = '.'
    pid = None
    args = sys.argv[1:]
    for i, a in enumerate(args):
        if a == '--project':
            pid = args[i + 1]
        elif not a.startswith('--'):
            d = a

    cj = os.path.join(d, 'canvas.json')
    if not os.path.exists(cj):
        print(f'  ✗ 找不到 {cj}'); sys.exit(1)
    cfg = json.load(open(cj, encoding='utf-8'))
    nodes = cfg.get('nodes', {})
    pid = pid or cfg.get('projectId') or cfg.get('canvas')

    bad = 0
    fmt = lambda t: time.strftime('%H:%M', time.localtime(t)) if t else '—'

    # ── ① 节点 → 本地 ────────────────────────────────────────────
    print(f"  ① 节点 vs 本地（画布上是否又生成过）")
    for sid, nid in nodes.items():
        local = None
        for cand in (f'frames/{sid}.png', f'frames/{sid}.jpg', f'sheets/{sid}.png'):
            if os.path.exists(os.path.join(d, cand)):
                local = cand; break
        if not local or not (pid and str(nid).startswith('node_')):
            continue
        nt = node_latest(pid, nid)
        if nt is None:
            print(f'     ? {sid} 节点查询失败（dreamina-canvas 不可用？）'); continue
        lt = os.path.getmtime(os.path.join(d, local))
        stale = nt - lt > TOL
        bad += stale
        print(f"     {'⚠ 本地过期' if stale else '✓'} {sid:<5} 节点 {fmt(nt)}  本地 {fmt(lt)}"
              + (f'  → 需重下 {local}' if stale else ''))

    # ── ② 本地内部：烘图的产物 vs 源图 ───────────────────────────
    print(f"\n  ② 封面/尾帧 vs 其源帧（烘进图里的会悄悄过期）")
    for prod, srcs in [('cover/封面.png', cfg.get('cover_src')),
                       ('cover/封面-3x4.png', cfg.get('cover_src')),
                       ('base/尾帧.png', cfg.get('tail_src'))]:
        p = os.path.join(d, prod)
        if not os.path.exists(p):
            continue
        if not srcs:
            print(f'     ? {prod} 未在 canvas.json 记录源帧（cover_src / tail_src），无法核对')
            continue
        for src in ([srcs] if isinstance(srcs, str) else srcs):
            sp = os.path.join(d, src)
            if not os.path.exists(sp):
                print(f'     ✗ {prod} 的源 {src} 不存在'); bad += 1; continue
            stale = os.path.getmtime(sp) - os.path.getmtime(p) > TOL
            bad += stale
            print(f"     {'⚠ 过期' if stale else '✓'} {prod:<18} 源 {src} "
                  f"({fmt(os.path.getmtime(sp))}) vs 产物 ({fmt(os.path.getmtime(p))})")

    # ── ③ 成片 vs 所有输入 ───────────────────────────────────────
    print(f"\n  ③ 成片 vs 全部输入")
    finals = sorted(glob.glob(os.path.join(d, 'final/*.mp4')))
    if not finals:
        print('     （还没有成片）')
    else:
        fin = max(finals, key=os.path.getmtime)
        newest_src = 0; who = ''
        for pat in ('build/*.png', 'cover/封面.png', 'base/尾帧.png',
                    'layers/*.png', 'narr/*.mp3'):
            for f in glob.glob(os.path.join(d, pat)):
                if os.path.getmtime(f) > newest_src:
                    newest_src = os.path.getmtime(f); who = f
        stale = newest_src - os.path.getmtime(fin) > TOL
        bad += stale
        print(f"     {'⚠ 该重合成' if stale else '✓'} {os.path.basename(fin)} "
              f"({fmt(os.path.getmtime(fin))})  最新输入 {who} ({fmt(newest_src)})")

    print(f"\n  {'✗ 有过期项，先补齐再合成' if bad else '✓ 全部对齐，可以合成'}")
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
