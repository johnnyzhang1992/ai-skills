#!/usr/bin/env python3
"""逐屏截图，只依赖本机已装的 Chrome / Edge / Chromium，不碰 playwright。

preview.py 走 playwright，要另外下几百兆的 Chromium；本机浏览器其实就够用。
用法：
    python3 scripts/shots.py person.svg -o shots
    python3 scripts/shots.py person.svg -o shots -p 1,4,11

输出 shots/s01.png …（2 倍分辨率，750×1000 每屏）。
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile

BROWSERS = [
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge',
    '/Applications/Chromium.app/Contents/MacOS/Chromium',
    '/usr/bin/google-chrome',
    '/usr/bin/chromium',
    '/usr/bin/chromium-browser',
]


def find_browser():
    for p in BROWSERS:
        if os.path.exists(p):
            return p
    for name in ('google-chrome', 'chromium', 'chrome', 'msedge'):
        p = shutil.which(name)
        if p:
            return p
    return None


def screen_count(svg):
    m = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', svg)
    if not m:
        return 0, 0
    w, h = float(m.group(1)), float(m.group(2))
    return int(w), int(round(h / 1000)) if h > 1000 else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('svg')
    ap.add_argument('-o', '--out', default='shots')
    ap.add_argument('-p', '--pages', default='', help='只截这几屏，逗号分隔，从 1 开始')
    args = ap.parse_args()

    svg = open(args.svg, encoding='utf-8').read()
    w, n = screen_count(svg)
    if n == 0:
        sys.exit('读不出 viewBox，确认传的是 lifeline 生成的 svg')

    pages = [int(x) for x in args.pages.split(',') if x.strip()] if args.pages else list(range(1, n + 1))
    bad = [p for p in pages if not 1 <= p <= n]
    if bad:
        sys.exit(f'屏号超出范围：{bad}，这个图共 {n} 屏')

    browser = find_browser()
    if not browser:
        sys.exit('没找到 Chrome / Edge / Chromium，装一个或改 scripts/shots.py 里的路径')

    os.makedirs(args.out, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix='lifeline-shots-')
    for p in pages:
        html = (
            '<!DOCTYPE html><html><head><meta charset="utf-8"><style>'
            'body{margin:0}.seg{width:%dpx;height:1000px;overflow:hidden;position:relative}'
            '.seg svg{position:absolute;top:-%dpx;left:0}'
            '</style></head><body><div class="seg">%s</div></body></html>'
            % (w, (p - 1) * 1000, svg)
        )
        f = os.path.join(tmp, f'p{p}.html')
        open(f, 'w', encoding='utf-8').write(html)
        out = os.path.join(args.out, f's{p:02d}.png')
        subprocess.run([
            browser, '--headless', '--disable-gpu', '--no-sandbox', '--hide-scrollbars',
            '--force-device-scale-factor=2', f'--window-size={int(w)},1000',
            f'--screenshot={out}', 'file://' + f,
        ], capture_output=True)
        if not os.path.exists(out):
            sys.exit(f'第 {p} 屏截图失败，浏览器返回空。试试手动跑：{browser} --headless ...')
        print(f'{out}  {os.path.getsize(out) // 1024}KB')

    shutil.rmtree(tmp, ignore_errors=True)
    print(f'\n{n} 屏，截了 {len(pages)} 张，在 {args.out}/')


if __name__ == '__main__':
    main()
