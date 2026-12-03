# 生图后端

## 内置 ImageGen

- Agent 读取 `prompts/narrative/*.md` 和 `prompts/cover.md`，逐幅调用 ImageGen。
- 请求 1024×1536（2:3），由 `normalize_image` 取顶部 3:4 裁掉右下角水印后放大到 1080×1440。
- 无参考图、无种子；一致性依赖角色块文本，每幅 prompt 必须带同一份 `face` 骨相与 `constants`。
- 输出右下角带“Qoder AI生成”水印，必须走 2:3 裁切；用 3:4 直出会把水印留在成品里。
- 没有外部后端时可以用它出正式稿，但 QC 要逐张核对形象一致，并向用户说明一致性上限。

`generate_images.py --provider imagegen` 不直接调用模型，只写 `imagegen-manifest.json`；agent 按 manifest 逐项调用。

## 外部参考图 API

`generate_images.py --provider external` 读取：

- `IMAGE_API_BASE`
- `IMAGE_API_KEY`
- `IMAGE_API_MODEL`

请求契约：

```text
POST ${IMAGE_API_BASE}/images
Authorization: Bearer ${IMAGE_API_KEY}
Content-Type: application/json

{
  "model": "${IMAGE_API_MODEL}",
  "prompt": "...",
  "size": "1080x1440",
  "reference_images": [{"name": "front.png", "b64": "..."}]
}

200 response: {"image_b64": "..."} 或 {"image_url": "..."}
```

- 每次请求传当前 prompt + 对应阶段定妆图/封面参考 + 可选参考画像（公有领域或可授权）。
- 密钥不写入仓库；缺密钥时向用户索取，不打印、不猜测。
- 外部 API 不支持参考图时，停止并报告，不静默退化为纯文本。

## 切换

- 正式出图默认 external；内置只做试跑。
- 由用户显式选择；不静默切换。
- 同一套 prompt 在两种后端间保持同源；参考图只在支持参考图的后端使用。
- 一次完整运行预计 30–40 次生成（含定妆图、封面参考、2 张封面候选与重试）。
