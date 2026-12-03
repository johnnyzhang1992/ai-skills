#!/usr/bin/env python3
"""生成一个「点按钮复制」的页面，用来把长图以富文本形式粘进公众号编辑器。

为什么不用 ⌘A ⌘C / 开发者工具的 Copy element：
  - Copy element 只往剪贴板放 text/plain，粘进编辑器就是一坨源码
  - 整页 ⌘A 会把页面其他节点一起带上，微信有时整段放弃 svg
这个页面的按钮把 <svg> 渲染后的节点写进 text/html，粘过去才是图。

用法：
  python3 copy_page.py ../out/person.svg -o person-copy.html
  cd 到该目录起个本地服务（file:// 下 Clipboard API 不可用）：
  python3 -m http.server 8787 --bind 127.0.0.1
  浏览器打开 http://127.0.0.1:8787/person-copy.html，点「复制长图」
"""
import argparse
import os
import sys

TEMPLATE = '''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>复制长图</title>
<style>
  body{{margin:0;background:#f4f4f4;font:14px/1.7 -apple-system,"PingFang SC",sans-serif;color:#222}}
  .bar{{position:sticky;top:0;z-index:9;background:#fff;border-bottom:1px solid #e3e3e3;padding:12px 18px;display:flex;gap:14px;align-items:center;flex-wrap:wrap}}
  button{{font:15px/1 -apple-system,"PingFang SC",sans-serif;padding:11px 20px;border:0;border-radius:8px;background:#2C6E6A;color:#fff;cursor:pointer}}
  button:active{{opacity:.8}}
  #msg{{color:#2C6E6A;font-size:13px}}
  .hint{{color:#777;font-size:13px}}
  #art{{max-width:750px;margin:0 auto;background:#fff}}
</style></head>
<body>
<div class="bar">
  <button id="copy">复制长图</button>
  <span id="msg">点一下，然后去公众号编辑器 ⌘V</span>
  <span class="hint">复制的是渲染节点，不是源码</span>
</div>
<div id="art">{svg}</div>
<script>
document.getElementById('copy').addEventListener('click', async function () {{
  var msg = document.getElementById('msg');
  var art = document.getElementById('art');
  var svg = art.querySelector('svg');
  if (!svg) {{ msg.textContent = '没找到长图'; return; }}

  // 首选：把渲染好的节点写进剪贴板的 text/html
  try {{
    var html = svg.outerHTML;
    if (window.ClipboardItem && navigator.clipboard && window.isSecureContext) {{
      await navigator.clipboard.write([new ClipboardItem({{
        'text/html': new Blob([html], {{ type: 'text/html' }}),
        'text/plain': new Blob([html], {{ type: 'text/plain' }})
      }})]);
      msg.textContent = '已复制（富文本）。去编辑器 ⌘V';
      return;
    }}
  }} catch (e) {{ /* 落到下一个办法 */ }}

  // 备选：选中真实节点再走 execCommand，剪贴板里同样是富文本
  try {{
    var r = document.createRange();
    r.selectNodeContents(art);
    var sel = window.getSelection();
    sel.removeAllRanges();
    sel.addRange(r);
    var ok = document.execCommand('copy');
    sel.removeAllRanges();
    msg.textContent = ok ? '已复制（选区方式）。去编辑器 ⌘V' : '复制失败，手动 ⌘A ⌘C';
  }} catch (e) {{
    msg.textContent = '复制失败：' + e.message;
  }}
}});
</script>
</body></html>'''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('svg')
    ap.add_argument('-o', '--out', required=True)
    a = ap.parse_args()

    svg = open(a.svg, encoding='utf-8').read().strip()
    if '<svg' not in svg:
        sys.exit(f'{a.svg} 里没有 <svg>')
    html = TEMPLATE.format(svg=svg)
    open(a.out, 'w', encoding='utf-8').write(html)
    kb = len(html.encode()) / 1024
    d = os.path.dirname(os.path.abspath(a.out)) or '.'
    print(f'written {a.out}  {kb:.0f}KB')
    print(f'起服务：cd {d} && python3 -m http.server 8787 --bind 127.0.0.1')
    print(f'打开： http://127.0.0.1:8787/{os.path.basename(a.out)}')


if __name__ == '__main__':
    main()
