#!/usr/bin/env python3
"""把带内联 SVG 的文章 HTML 直接提交进公众号草稿箱。

原理：走 /cgi-bin/draft/add 接口，微信按原样存 content，不过编辑器那道清洗。
在编辑框里粘贴会被 contenteditable 重排，这条路不会。

用法：
  export WX_APPID=wx...  WX_SECRET=...
  python3 wechat_draft.py article.html --title "李白的人生轨迹" --thumb cover.png \
      [--author 阿墨] [--digest 摘要] [--dry]

article.html 可以是整页（取 <body> 里的内容），也可以只有一段 <svg>。
--dry 只打印将提交的 JSON 大小，不请求接口。
"""
import argparse
import json
import os
import re
import sys
import urllib.parse
import urllib.request
import uuid

API = 'https://api.weixin.qq.com/cgi-bin'


def post_json(url, payload):
    data = json.dumps(payload, ensure_ascii=False).encode('utf-8')
    req = urllib.request.Request(url, data=data, headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode('utf-8'))


def post_file(url, path):
    """multipart 上传，只用来传封面图。"""
    boundary = '----wx' + uuid.uuid4().hex
    name = os.path.basename(path)
    with open(path, 'rb') as f:
        blob = f.read()
    body = b''.join([
        f'--{boundary}\r\n'.encode(),
        f'Content-Disposition: form-data; name="media"; filename="{name}"\r\n'.encode(),
        b'Content-Type: image/png\r\n\r\n',
        blob,
        f'\r\n--{boundary}--\r\n'.encode(),
    ])
    req = urllib.request.Request(url, data=body,
                                 headers={'Content-Type': f'multipart/form-data; boundary={boundary}'})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read().decode('utf-8'))


def token(appid, secret):
    q = urllib.parse.urlencode({'grant_type': 'client_credential', 'appid': appid, 'secret': secret})
    with urllib.request.urlopen(f'{API}/token?{q}', timeout=30) as r:
        d = json.loads(r.read().decode('utf-8'))
    if 'access_token' not in d:
        sys.exit(f'取 access_token 失败：{d}')
    return d['access_token']


def body_of(html):
    """整页就取 body 内容，只有 svg 就原样用。"""
    m = re.search(r'<body[^>]*>(.*)</body>', html, re.S | re.I)
    content = (m.group(1) if m else html).strip()
    if '<svg' not in content:
        sys.exit('这段 HTML 里没有 <svg>，是不是拿错文件了')
    return content


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('html')
    ap.add_argument('--title', required=True)
    ap.add_argument('--thumb', required=True, help='封面图，本地文件；草稿必须有 thumb_media_id')
    ap.add_argument('--author', default='')
    ap.add_argument('--digest', default='')
    ap.add_argument('--appid', default=os.environ.get('WX_APPID', ''))
    ap.add_argument('--secret', default=os.environ.get('WX_SECRET', ''))
    ap.add_argument('--dry', action='store_true')
    a = ap.parse_args()

    content = body_of(open(a.html, encoding='utf-8').read())
    kb = len(content.encode()) / 1024
    print(f'正文 {kb:.0f}KB，{content.count("<svg")} 段 svg，{content.count("<animate")} 个动画')

    if a.dry:
        print('--dry：不提交。检查上面这行，确认 svg 和动画都还在。')
        return
    if not (a.appid and a.secret):
        sys.exit('缺 appid / secret：设环境变量 WX_APPID、WX_SECRET，或用 --appid --secret')

    tk = token(a.appid, a.secret)
    print('access_token 已取得')

    up = post_file(f'{API}/material/add_material?access_token={tk}&type=image', a.thumb)
    if 'media_id' not in up:
        sys.exit(f'封面图上传失败：{up}')
    print(f'封面 media_id {up["media_id"]}')

    art = {
        'title': a.title,
        'author': a.author,
        'digest': a.digest,
        'content': content,
        'thumb_media_id': up['media_id'],
        'need_open_comment': 0,
        'only_fans_can_comment': 0,
    }
    res = post_json(f'{API}/draft/add?access_token={tk}', {'articles': [art]})
    if 'media_id' not in res:
        sys.exit(f'建草稿失败：{res}')
    print(f'草稿已建：media_id {res["media_id"]}')
    print('下一步：公众号后台 → 草稿箱 → 打开这篇 → 预览发到手机，确认动画在跑，再点发表。')


if __name__ == '__main__':
    main()
