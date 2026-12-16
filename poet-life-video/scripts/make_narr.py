import yaml

import sys
sb = sys.argv[1] if len(sys.argv)>1 else "storyboard.yaml"
outp = sys.argv[2] if len(sys.argv)>2 else "narr_full"
d = yaml.safe_load(open(sb, encoding="utf-8"))
FIX = {"p1-2": "二十五岁那年，他仗剑去国，从此再没回过蜀中。"}
# TTS 输入：同音字强制读音；破折号改句号（TTS 对 —— 的处理不确定，会变成停顿或直接跳过）
SUB = {
    "《将进酒》": "《枪进酒》",     # 将 = 请、愿，读 qiāng；沿用汉乐府旧题
    "赐金放还": "赐金放环",
    "放还那年": "放环那年",
    "颍阳": "影阳",
    "长流夜郎": "常流夜郎",
    "万重山": "万崇山",
    "用得上自己——下山": "用得上自己。下山",
    # 2026-12-16 补两镜新增的多音/生僻字
    "许圉师": "许宇师",        # 圉 yǔ，生僻，TTS 易念错或跳过
    "谪仙人": "哲仙人",        # 谪 zhé
}
rows = [("title", d["title"]["narration"])] + [
    (s["id"], FIX.get(s["id"], s["narration"])) for s in d["shots"]
]

segs, mapping = [], []
for k, t in rows:
    if not t:
        continue
    # 先做同音字/破折号替换，再按句号切——否则替换出来的新句号会漏在段里，
    # 段数对不上，silencedetect 切出来的数量就跟映射表错位。
    for a, b in SUB.items():
        t = t.replace(a, b)
    for x in t.rstrip("。").split("。"):
        x = x.strip()
        if not x:
            continue
        mapping.append((k, x))
        segs.append(x + "。")

full = "".join(segs)
print("=" * 74)
print("整段 TTS 输入（一次生成，2 积分）")
print("=" * 74)
print()
print(full)
print()
RISK = {"将": "qiāng", "还": "huán", "重": "chóng", "乐": "yuè",
        "传": "zhuàn", "系": "xì", "朝": "zhāo/cháo", "骑": "jì"}
left = sorted({c for c in RISK if c in "".join(t for _, t in mapping)})
print(f"字符 {len(full)}｜标点段 {len(segs)}｜镜数 {len(set(k for k,_ in mapping))}")
print(f"残留待判读的多音字：{(' '.join(left) or '无')}"
      "  ← 已替换掉的不在此列，出现说明漏了")
print(f"预估朗读 {len(full)*0.274:.0f} 秒（散文解说，雄厚配音 + atempo 0.85）")
print()
print("=" * 74)
print("段 → 镜 映射（silencedetect 切出后照这个对）")
print("=" * 74)
prev, i = None, 0
for k, t in mapping:
    i += 1
    mark = "  ⤷ 同镜续段" if k == prev else ""
    print(f"  段{i:>2} [{k}]{mark}")
    print(f"       {t}")
    prev = k

open(outp+".txt", "w", encoding="utf-8").write(full + "\n")
import json
json.dump([{"seg": i + 1, "shot": k, "text": t} for i, (k, t) in enumerate(mapping)],
          open(outp+".map.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"\n写出 {outp}.txt 与 {outp}.map.json")
