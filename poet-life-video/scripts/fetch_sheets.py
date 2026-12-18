"""把画布节点的最新产物拉回 sheets/ ——按 createdAt 取最新，不按列表顺序。

踩过两次的坑：
  · `resources[-1]` 拿到的是**最旧**的一张（服务端返回顺序不是时间序），
    于是"重出之后本地还是旧图"，看起来像提示词没生效。
  · 节点的 title 写着"待重出"，但产物时间才是真相。所以这里把每张图的
    resourceId + 生成时间打进 sheets/resources.json，供核对。

用法：
  python3 fetch_sheets.py --project-id <uuid> --nodes canvas_nodes.json \\
      [--outdir sheets] [--since 2026-12-18] [--dry-run]

--since 给了日期时，如果某镜最新产物早于该日期，会在末尾集中告警
（说明那次重出没提交成功，或提交到了别的节点）。
"""
import argparse
import datetime
import hashlib
import json
import os
import subprocess
import sys


def node_show(pid, nid):
    out = subprocess.run(
        ["dreamina-canvas", "node", "show", "--node-id", nid,
         "--project-id", pid, "--format", "json"],
        capture_output=True, text=True).stdout
    try:
        return json.loads(out)["data"]["nodes"][0]["node"]
    except Exception:
        sys.exit(f"读取节点失败：{nid}\n{out[:300]}")


def newest(node):
    """按 createdAt 取最新；同刻取 resourceId 较大的那个（稳定兜底）。"""
    res = [r for r in (node.get("resources") or []) if r.get("type") == "image"]
    if not res:
        return None
    return max(res, key=lambda r: (r.get("createdAt", 0), r.get("resourceId", "")))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project-id", required=True)
    ap.add_argument("--nodes", default="canvas_nodes.json")
    ap.add_argument("--outdir", default="sheets")
    ap.add_argument("--since", default=None, help="YYYY-MM-DD；早于此日期的产物告警")
    ap.add_argument("--ext", default=".jpg")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    ids = json.load(open(a.nodes, encoding="utf-8"))
    os.makedirs(a.outdir, exist_ok=True)
    since = datetime.datetime.fromisoformat(a.since) if a.since else None
    prov, stale = {}, []

    for shot in sorted(ids, key=lambda s: (len(s), s)):
        if not shot.startswith("s"):
            continue
        nid = ids[shot]
        node = node_show(a.project_id, nid)
        r = newest(node)
        if not r:
            print(f"  {shot:<5} 无图产物（status={node.get('status')}）")
            stale.append((shot, None, "无产物"))
            continue
        ts = datetime.datetime.fromtimestamp(r["createdAt"] / 1000)
        prov[shot] = {"nodeId": nid, "resourceId": r["resourceId"],
                      "createdAt": ts.strftime("%Y-%m-%d %H:%M:%S")}
        flag = ""
        if since and ts < since:
            flag = "  ⚠ 早于 --since，重出可能没提交成功"
            stale.append((shot, ts, "早于 since"))
        print(f"  {shot:<5} {r['resourceId'][:8]}  {ts:%m-%d %H:%M:%S}  "
              f"共{len(node.get('resources') or [])}张{flag}")
        if a.dry_run:
            continue
        dst = os.path.join(a.outdir, f"{shot}{a.ext}")
        # 坑：`resource download` 遇到已存在的目标文件会返回
        #   {"ok":false,"error":{"code":7,"detail":"The download destination already exists."}}
        # 且退出码不一定是 0，静默 catch 就会出现"以为下载了、其实还是旧图"。
        # 所以：先删目标，再下，再核对服务端返回的 sha256。
        if os.path.exists(dst):
            os.remove(dst)
        res = subprocess.run(["dreamina-canvas", "resource", "download", r["resourceId"],
                              "--project-id", a.project_id, "-o", dst, "--format", "json"],
                             capture_output=True, text=True)
        try:
            j = json.loads(res.stdout)
        except Exception:
            sys.exit(f"{shot} 下载返回非 JSON：{res.stdout[:200]}{res.stderr[:200]}")
        if not j.get("ok") or not os.path.exists(dst):
            sys.exit(f"{shot} 下载失败：{j.get('error')}")
        sha = j.get("data", {}).get("sha256", "")
        got = hashlib.sha256(open(dst, "rb").read()).hexdigest()
        if sha and got != sha:
            sys.exit(f"{shot} 校验失败：服务端 {sha[:12]} ≠ 本地 {got[:12]}")
        prov[shot]["bytes"] = os.path.getsize(dst)
        prov[shot]["sha256"] = got[:16]

    if not a.dry_run:
        json.dump(prov, open(os.path.join(a.outdir, "resources.json"), "w"),
                  ensure_ascii=False, indent=1)
        print(f"\n写 {a.outdir}/resources.json（{len(prov)} 镜）")
    if stale:
        print("\n⚠ 这些镜的产物不是新的，核对一下画布里到底提交到哪个节点了：")
        for shot, ts, why in stale:
            print(f"  {shot}: {why}" + (f"（{ts:%m-%d %H:%M}）" if ts else ""))


if __name__ == "__main__":
    main()