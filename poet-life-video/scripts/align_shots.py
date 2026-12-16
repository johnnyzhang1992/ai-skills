"""silencedetect 段 → 镜 的对齐。

思路：不搜全局最优，而是
  1. 按每镜字数算出「理论上该在哪一秒切换」（累计字数 × 语速）
  2. 把这些理论点**单调吸附**到最近的检测边界（只准往后走，不准回退）

比 DP 稳：DP 的代价函数只看单镜时长偏差，会把「前半句归错下一镜」
判成可接受方案（实测 p3 只拿到前半句，0.130 秒/字）。
吸附法天然保证顺序，且不会把整段语音丢掉。

用法：python3 align_shots.py <音频> --map <narr_full.map.json>
"""
import argparse
import json
import re
import subprocess
import sys

ap = argparse.ArgumentParser()
ap.add_argument("audio")
ap.add_argument("--map", default="narr_map.json")
ap.add_argument("--out", default="narr_shots.json")
ap.add_argument("--d", type=float, default=0.18,
                help="最短静音时长。TTS 的句间换气常只有 0.06–0.10 s，"
                     "默认 0.18 会漏掉，导致该处无候选可吸附、切点被推到 2–3 秒外")
ap.add_argument("--noise", type=float, default=-33.0,
                help="静音判定阈值 dB。成片 mean 归一到 −15 后，"
                     "−33dB 太严（要掉 18dB 才算静音），−28dB 更合适")
A = ap.parse_args()

mp = json.load(open(A.map, encoding="utf-8"))
out = subprocess.run(["ffmpeg", "-hide_banner", "-i", A.audio, "-af",
                      f"silencedetect=noise={A.noise}dB:d={A.d}", "-f", "null", "-"],
                     capture_output=True, text=True).stderr
s0 = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", out)]
s1 = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", out)]
dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                            "-of", "csv=p=0", A.audio], capture_output=True, text=True).stdout)
speech, prev = [], 0.0
for a, b in zip(s0, s1):
    if a - prev > 0.20:
        speech.append((prev, a))
    prev = b
if dur - prev > 0.20:
    speech.append((prev, dur))
N = len(speech)

# 按镜聚合
# ⚠ 不能数 len(text)：标点处 TTS 插停顿，比一个字更费时间，
#   把「，」「。」当字算会让 rate 系统性偏快（实测 0.273 vs 真值 0.305，
#   累计漂 1.2 s），再叠加「只准往后走」的单调吸附，一处偏晚就连锁到后面全错。
PUNCT = "，。？、；：「」《》（）·— \n"
def nchars(t):
    return sum(1 for c in t if c not in PUNCT)
order, chars = [], {}
for m in mp:
    if m["shot"] not in chars:
        order.append(m["shot"])
        chars[m["shot"]] = 0
    chars[m["shot"]] += nchars(m["text"])
S = len(order)
total = sum(chars.values())
rate = dur / total

# 候选切换点：每个检测段的起点
cands = [0.0] + [a for a, _ in speech[1:]] + [dur]
# 理论切换点：累计字数 × 语速
cum, want = 0, [0.0]
for k in order:
    cum += chars[k]
    want.append(min(dur, cum * rate))
want = want[:S + 1]

# 边界序列上做单调 DP：第 j 个切换点选第 i 个候选，索引严格递增，
# 最小化 Σ|t − 理论点|。贪心逐点吸附会把误差往后传（p1-2 提前 1.3 秒，
# p2a 就多吃 2.5 秒），DP 能全局摊平。
C = len(cands)
INF = float("inf")
dp = [[INF] * C for _ in range(S + 1)]
bk = [[-1] * C for _ in range(S + 1)]
for i in range(C):
    dp[1][i] = abs(cands[i] - want[1])
for j in range(2, S):
    for i in range(1, C):
        best, bi = min(((dp[j - 1][k], k) for k in range(i) if dp[j - 1][k] < INF),
                       default=(INF, -1))
        if bi >= 0:
            dp[j][i] = best + abs(cands[i] - want[j])
            bk[j][i] = bi
# 末点固定在 dur
best, bi = min(((dp[S - 1][k], k) for k in range(1, C) if dp[S - 1][k] < INF),
               default=(INF, -1))
cuts = [0.0] * S + [dur]
if bi >= 0:
    cuts[S - 1] = cands[bi]
    for j in range(S - 1, 1, -1):
        bi = bk[j][bi]
        cuts[j - 1] = cands[bi]
    cuts[0] = 0.0
else:
    cuts, last = [0.0], 0
    for j in range(1, S):
        bi = min(range(last + 1, len(cands)), key=lambda i: abs(cands[i] - want[j]),
                 default=last + 1)
        cuts.append(cands[min(bi, len(cands) - 1)])
        last = bi
    cuts.append(dur)

print(f"音频 {dur:.2f} s｜检测段 {N}｜镜数 {S}｜语速 {rate:.3f} 秒/字\n")
print(f"{'镜':<7}{'起':>7}{'止':>7}{'可见':>7}{'每字':>7}{'偏差':>7}  该镜文案")
print("-" * 88)
rows = []
for i, k in enumerate(order):
    a, b = cuts[i], cuts[i + 1]
    per = (b - a) / chars[k]
    dev = (b - a) - chars[k] * rate
    rows.append({"shot": k, "start": round(a, 3), "end": round(b, 3),
                 "chars": chars[k], "dur": round(b - a, 3)})
    txt = "".join(m["text"] for m in mp if m["shot"] == k)
    print(f"{k:<7}{a:>7.2f}{b:>7.2f}{b-a:>7.2f}{per:>7.3f}{dev:>+7.2f}  {txt[:24]}")

pr = [r["dur"] / r["chars"] for r in rows]
print("-" * 88)
print(f"每字时长 min {min(pr):.3f} max {max(pr):.3f} 极差 {max(pr)-min(pr):.3f}"
      f"（判据 ≤0.05）")
print(f"成片约 {rows[-1]['end'] + 1.2:.1f} s")
json.dump({"duration": round(dur, 3), "rate": round(rate, 4), "shots": rows},
          open(A.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"写出 {A.out}")
