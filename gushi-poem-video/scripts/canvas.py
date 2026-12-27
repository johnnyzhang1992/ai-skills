#!/usr/bin/env python3
"""即梦画布助手：建节点 / 整组重传 / 回读 / 按时间取最新产物。

  python3 canvas.py new     --name 画布名
  python3 canvas.py upload  --file 图.png --project <pid>
  python3 canvas.py image   --project <pid> --title 帧1 --prompt-file f1.txt --ref res:xxx --ref node:yyy
  python3 canvas.py image   --project <pid> --title 基线帧 --prompt-file b.txt --mode t2i   # 裸奔不挂参考图
  python3 canvas.py video   --project <pid> --title 视频1 --prompt-file v1.txt --ref node:img1 --duration 7
  python3 canvas.py read    --project <pid> --nodes n1,n2,n3
  python3 canvas.py dl      --project <pid> --node <nid> --out imgs/f1.jpg
  python3 canvas.py ls      --project <pid>

⚠ 建节点一律不带 --run —— 生成由用户点。
"""
import argparse, json, os, subprocess

CLI = 'dreamina-canvas'


def run(args):
    r = subprocess.run([CLI] + args + ['--format', 'json', '--non-interactive'],
                       capture_output=True, text=True)
    try:
        return json.loads(r.stdout)
    except Exception:
        return {'ok': False, 'raw': r.stdout[:300], 'err': r.stderr[:300]}


def latest_resource(project, node):
    """节点 resources 不按时间排且留全部历史——必须排序"""
    d = run(['node', 'show', '--node-id', node, '--project-id', project])
    nd = d['data']['nodes'][0]['node']
    res = sorted(nd.get('resources') or [], key=lambda r: -(r.get('createdAt') or 0))
    return nd, res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['new', 'upload', 'image', 'video', 'read', 'dl', 'ls', 'pull'])
    ap.add_argument('--name'); ap.add_argument('--file'); ap.add_argument('--project')
    ap.add_argument('--title'); ap.add_argument('--prompt-file'); ap.add_argument('--ref', action='append', default=[])
    ap.add_argument('--nodes'); ap.add_argument('--node'); ap.add_argument('--out')
    ap.add_argument('--duration', default='6'); ap.add_argument('--resolution', default='1.5K')
    ap.add_argument('--model', default='high_aes_general_v50_flash',
                    help='默认 Seedream 5.0 Flash（1.5K＝3 分）；5.5 是 4 分'); ap.add_argument('--vmodel', default='seedance_2.0_mini')
    ap.add_argument('--mode', default=None, help='i2i（挂参考图）或 t2i（裸奔）；不传时自动：有 --ref 走 i2i，无 ref 走 t2i（2026-12-26 刘禹锡期修：以前默认 i2i，忘传 --ref 静默建失败）')
    ap.add_argument('--ratio', default='9:16', help='画幅比例，默认 9:16；方图 1:1、长卷 21:9 要显式传（以前写死 9:16，2026-12-22 多建过一张 9:16 图）')
    a = ap.parse_args()

    if a.cmd == 'new':
        d = run(['canvas', 'create', a.name])          # 名字是位置参数，不是 --name
        p = d.get('data', {}).get('project', {})
        print(f"  projectId: {p.get('projectId')}\n  webUrl   : {p.get('webUrl')}")
    elif a.cmd == 'upload':
        d = run(['resource', 'upload', '--project-id', a.project, '--file', a.file])
        print(f"  resourceId: {d.get('data',{}).get('resourceId')}")
    elif a.cmd in ('image', 'video'):
        pr = open(a.prompt_file, encoding='utf-8').read()
        mode = a.mode or ('i2i' if a.ref else 't2i')
        if a.cmd == 'image':
            args = ['node', 'create', 'image', '--project-id', a.project, '--title', a.title,
                    '--mode', mode, '--model', a.model, '--ratio', a.ratio,
                    '--resolution', a.resolution, '--count', '1', '--prompt', pr]
        else:
            args = ['node', 'create', 'video', '--project-id', a.project, '--title', a.title,
                    '--mode', 'first_last_frame', '--model', a.vmodel, '--ratio', a.ratio,
                    '--resolution', '720p', '--duration', a.duration, '--count', '1', '--prompt', pr]
        for r in a.ref: args += ['--ref', r]
        d = run(args)          # run() 已追加 --format json --non-interactive；不带 --run，生成由用户点
        nid = (d.get('data', {}).get('node') or {}).get('nodeId')
        print(f"  {'image' if a.cmd=='image' else 'video'} 节点: {nid}  ok={d.get('ok')}  （未生成，等用户点）")
    elif a.cmd == 'read':
        for n in a.nodes.split(','):
            nd, res = latest_resource(a.project, n)
            g = nd.get('generation') or {}
            refs = [f"{r['kind']}:{r['id'][:8]}" for r in g.get('references', [])]
            disk = open(a.prompt_file, encoding='utf-8').read() if a.prompt_file else None
            same = (g.get('prompt', '').strip() == disk.strip()) if disk else None
            print(f"  {n}  {nd['status']:<8}{g.get('model')} {g.get('ratio')} {g.get('resolution')} "
                  f"时长{g.get('durationSeconds','-')} refs={refs} 提示词一致={same}")
    elif a.cmd == 'dl':
        nd, res = latest_resource(a.project, a.node)
        if not res: print('  无产物'); return
        if os.path.exists(a.out): os.remove(a.out)     # 目标已存在会报错
        os.makedirs(os.path.dirname(a.out) or '.', exist_ok=True)   # 目录不存在会静默失败
        run(['resource', 'download', res[0]['resourceId'], '--project-id', a.project, '-o', a.out])
        ok = os.path.exists(a.out) and os.path.getsize(a.out) > 10000
        print(f"  {a.out} {'✓' if ok else '✗ 下载失败'}  {os.path.getsize(a.out)//1024 if ok else 0} KB"
              f"  （节点共 {len(res)} 张产物，取的是最新 {res[0]['resourceId'][:8]}）")
    elif a.cmd == 'pull':
        # 把画布上节点的最新提示词拉回本地（用户可能直接在即梦里改过文案）
        nd, _ = latest_resource(a.project, a.node)
        pr = (nd.get('generation') or {}).get('prompt', '')
        if not pr:
            print('  ✗ 节点没有提示词'); return
        open(a.out, 'w', encoding='utf-8').write(pr)
        print(f"  ✓ {a.out}  {len(pr)} 字符（摘自画布节点最新提示词）")
    elif a.cmd == 'ls':
        d = run(['node', 'ls', '--project-id', a.project])
        for n in d.get('data', {}).get('items', []):
            print(f"  {n['nodeId']:<18}{n['status']:<9}{n['title']}")


if __name__ == '__main__':
    main()
