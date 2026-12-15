#!/usr/bin/env python3
"""wan2.7-image 出图：支持参考图（URL 或本地文件转 base64）与组图模式。

实测（2026-12-15，token-plan 网关）：
  · 同步端点 12–14 秒直返，**不用轮询、不用建画布节点**
  · 参考图 0–9 张；PNG **不能带 alpha**；宽高各 240–8000；单张 ≤20 MB
  · 组图 `enable_sequential` 的 n **上限 12**，超了要拆批
  · 计费按 token：纯文 2887，挂 1 张锚点组图 16676，挂 2 张 base64 单图 19219
    ——**参考图的成本是纯文字的数倍**

用法：
    python3 -m scripts.wan_gen --prompt-file p.txt --ref 锚点.jpg --size 1024*1792 -o out.png
    python3 -m scripts.wan_gen --prompt-file set.txt --ref 锚点.jpg -n 12 --sequential --outdir sheets/
"""
import argparse
import base64
import json
import mimetypes
import os
import sys
import time
import urllib.error
import urllib.request

BASE = "https://token-plan.maas.qianwenaiapi.com/api/v1"
SYNC = f"{BASE}/services/aigc/multimodal-generation/generation"
ASYNC = f"{BASE}/services/aigc/image-generation/generation"
SEQ_MAX = 12


def key():
    return json.load(open(os.path.expanduser("~/.pi/agent/auth.json")))["qwen-token-plan-cn"]["key"]


def data_uri(path):
    from PIL import Image
    im = Image.open(path)
    if im.mode in ("RGBA", "LA", "P"):
        sys.exit(f"{path} 带透明通道，wan 不支持 PNG alpha——先转 RGB 存 JPEG/PNG")
    mime, _ = mimetypes.guess_type(path)
    if mime not in ("image/jpeg", "image/png", "image/bmp", "image/webp"):
        sys.exit(f"{path} 格式不支持：{mime}")
    w, h = im.size
    if not (240 <= w <= 8000 and 240 <= h <= 8000):
        sys.exit(f"{path} 尺寸越界 {w}x{h}（宽高都要在 240–8000）")
    if os.path.getsize(path) > 20 * 1024 * 1024:
        sys.exit(f"{path} 超过 20 MB")
    with open(path, "rb") as f:
        return f"data:{mime};base64," + base64.b64encode(f.read()).decode()


def post(url, payload, async_mode=False):
    req = urllib.request.Request(url, data=json.dumps(payload, ensure_ascii=False).encode(),
                                 method="POST")
    req.add_header("Content-Type", "application/json")
    req.add_header("Authorization", f"Bearer {key()}")
    if async_mode:
        req.add_header("X-DashScope-Async", "enable")
    try:
        return json.load(urllib.request.urlopen(req, timeout=900))
    except urllib.error.HTTPError as e:
        sys.exit(f"HTTP {e.code}: {e.read().decode()[:400]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompt-file", required=True)
    ap.add_argument("--ref", action="append", default=[], help="参考图，可重复，最多 9 张")
    ap.add_argument("--model", default="wan2.7-image")
    ap.add_argument("--size", default="1024*1792")
    ap.add_argument("-n", type=int, default=1)
    ap.add_argument("--sequential", action="store_true", help="组图模式，一次出多张且保持连贯")
    ap.add_argument("--palette", help='配色锁死，JSON：[{"hex":"#2A3A47","ratio":"45.00%"}]')
    ap.add_argument("--bbox", help='选区编辑，JSON：[[[x1,y1,x2,y2]]]')
    ap.add_argument("-o", "--out", default="out.png", help="单图输出名")
    ap.add_argument("--outdir", default=".", help="多图输出目录")
    ap.add_argument("--async-mode", action="store_true")
    a = ap.parse_args()

    if len(a.ref) > 9:
        sys.exit("参考图最多 9 张")
    if a.sequential and a.n > SEQ_MAX:
        print(f"⚠ 组图上限 {SEQ_MAX}，n={a.n} 会被拒；拆成多批")
    prompt = open(a.prompt_file, encoding="utf-8").read().strip()

    content = [{"image": data_uri(p)} for p in a.ref]
    content.append({"text": prompt})
    params = {"size": a.size, "n": a.n, "watermark": False}
    if a.sequential:
        params["enable_sequential"] = True
    if a.palette:
        params["color_palette"] = json.loads(a.palette)
    if a.bbox:
        params["bbox_list"] = json.loads(a.bbox)

    payload = {"model": a.model,
               "input": {"messages": [{"role": "user", "content": content}]},
               "parameters": params}

    t0 = time.time()
    if a.async_mode:
        d = post(ASYNC, payload, async_mode=True)
        tid = d["output"]["task_id"]
        while True:
            time.sleep(4)
            d = post(f"{BASE}/tasks/{tid}", {})
            if d["output"].get("task_status") in ("SUCCEEDED", "FAILED"):
                break
    else:
        d = post(SYNC, payload)
    el = time.time() - t0
    u = d.get("usage", {})
    print(f"{el:.1f} s｜{u.get('image_count', '?')} 张｜"
          f"input_tokens {u.get('input_tokens')}｜{u.get('size')}")

    urls = [c["image"] for ch in d["output"]["choices"]
            for c in ch["message"]["content"] if "image" in c]
    os.makedirs(a.outdir, exist_ok=True)
    for i, url in enumerate(urls, 1):
        f = a.out if len(urls) == 1 else os.path.join(a.outdir, f"{i:02d}.png")
        if os.path.exists(f):
            os.remove(f)          # 先删：下载遇同名会静默跳过
        urllib.request.urlretrieve(url, f)
        print("  存", f)
    print("URL 24 小时失效，已落地。")


if __name__ == "__main__":
    main()
