"""silencedetect 段 → 镜 的对齐（按镜，不按标点段）。

视频只需要 13 个切换点，不需要每句都对上。把 22 个检测段归成 14 组，
代价用「该镜字数×语速」估，但允许每组吃 1–4 个检测段，比按标点段对稳得多。

用法：python3 align_shots.py
"""
import json
import re
import subprocess
import sys

import argparse
_ap=argparse.ArgumentParser()
_ap.add_argument("audio")
_ap.add_argument("--map", default="narr_map.json")
_A=_ap.parse_args()
AUDIO=_A.audio
mp = json.load(open(_A.map, encoding="utf-8"))
out = subprocess.run(["ffmpeg", "-hide_banner", "-i", AUDIO, "-af",
                      "silencedetect=noise=-33dB:d=0.18", "-f", "null", "-"],
                     capture_output=True, text=True).stderr
s0 = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", out)]
s1 = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", out)]
dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                            "-of", "csv=p=0", AUDIO],
                           capture_output=True, text=True).stdout)
speech, prev = [], 0.0
for a, b in zip(s0, s1):
    if a - prev > 0.20:
        speech.append((prev, a))
    prev = b
if dur - prev > 0.20:
    speech.append((prev, dur))
N = len(speech)

# 按镜聚合文案
shots, order = {}, []
for m in mp:
    if m["shot"] not in shots:
        shots[m["shot"]] = []
        order.append(m["shot"])
    shots[m["shot"]].append(m["text"])
S = len(order)
chars = {k: sum(len(x) for x in v) for k, v in shots.items()}
rate = dur / sum(chars.values())
print(f"音频 {dur:.2f} s｜检测段 {N}｜镜数 {S}｜语速 {rate:.3f} 秒/字")

INF = float("inf")
dp = [[INF] * (N + 1) for _ in range(S + 1)]
bk = [[None] * (N + 1) for _ in range(S + 1)]
dp[0][0] = 0.0
for i in range(S + 1):
    for j in range(N + 1):
        if dp[i][j] == INF:
            continue
        if i < S:
            for take in (1, 2, 3, 4):
                if j + take <= N:
                    span = speech[j + take - 1][1] - speech[j][0]
                    c = abs(span - chars[order[i]] * rate)
                    if dp[i][j] + c < dp[i + 1][j + take]:
                        dp[i + 1][j + take] = dp[i][j] + c
                        bk[i + 1][j + take] = (i, j, take)
        if j < N and dp[i][j] < dp[i][j + 1]:
            dp[i][j + 1] = dp[i][j]
            bk[i][j + 1] = (i, j, 0)

res, i, j = [], S, N
while (i, j) != (0, 0):
    pi, pj, take = bk[i][j]
    if take:
        res.append((pi, pj, take))
    i, j = pi, pj
res.reverse()

print(f"总偏差 {dp[S][N]:.2f} s\n")
print(f"{'镜':<7}{'起':>7}{'止':>7}{'可见':>7}{'每字':>7}{'段':>4}  该镜文案")
print("-" * 88)
rows = []
for idx, j0, take in res:
    k = order[idx]
    a, b = speech[j0][0], speech[j0 + take - 1][1]
    per = (b - a) / chars[k]
    rows.append({"shot": k, "start": round(a, 3), "end": round(b, 3),
                 "chars": chars[k], "merged": take})
    txt = "".join(shots[k])
    print(f"{k:<7}{a:>7.2f}{b:>7.2f}{b-a:>7.2f}{per:>7.3f}{take:>4}  {txt[:26]}")

rates = [r["end"] - r["start"] for r in rows]
pr = [(r["end"] - r["start"]) / r["chars"] for r in rows]
print("-" * 88)
print(f"每字时长 min {min(pr):.3f} max {max(pr):.3f} 极差 {max(pr)-min(pr):.3f}")
print(f"可见时长合计 {sum(rates):.1f} s（含气口后成片约 {sum(rates)+S*0.85:.0f} s）")
json.dump({"duration": round(dur, 3), "rate": round(rate, 4),
           "deviation": round(dp[S][N], 2), "shots": rows},
          open("narr_shots.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("写出 narr_shots.json")
