# poet-life-video · 诗人生平竖屏解说视频

**骨架版，未定稿。** 内容层与分镜裁剪可用，出图／字幕／配音三块是开放问题。

把一位诗人做成 1080×1920 的竖屏解说视频。**内容不从零做**——直接吃
`poet-life-illustrations` 已经产出的 `pages.yaml`（生平查证、四格文案、每格的 `scene` 全在里头）。
这个技能解决的是**换介质**：长图给人划着读，视频由旁白带着走，所以一页四格要裁成一到两镜。

## 装

```bash
git clone git@github.com:johnnyzhang1992/ai-skills.git
cp -r ai-skills/poet-life-video ~/.workbuddy/skills/
cd ~/.workbuddy/skills/poet-life-video
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

需要 ffmpeg（成片那一步，当前未实现）。

## 现在能跑的两条命令

```bash
cd ~/.workbuddy/skills/poet-life-video

# 1) 长图 → 分镜表 + 预算 + 门禁
.venv/bin/python3 -m scripts.plan_video \
    ~/.workbuddy/skills/poet-life-illustrations/examples/li-bai-comic/pages.yaml \
    --out build/li-bai/storyboard.yaml

# 2) 分镜表 → 时间轴排期（渲染未实现）
.venv/bin/python3 -m scripts.build_video build/li-bai/storyboard.yaml --plan-only
```

`plan_video` 的选项：`--per-page N`（每页取几格）、`--pick p1:4,p2:2`（手工指定）、
`--emit`（只打 scene 段，拿去拼出图 prompt）、`--check`（严格门禁，退出码 1 表示不能进下一步）。

## 还差什么

见 `references/open-questions.md`。三块互相牵制，建议顺序：**画幅 → 配音形态 → 画面来源**，
定完才写渲染，否则会把参数钉死在错误的假设上。
