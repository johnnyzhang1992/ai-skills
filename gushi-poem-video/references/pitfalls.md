# 工具坑（都静默不报错）

## 即梦 CLI

| 坑 | 症状 | 正解 |
|---|---|---|
| **`node edit` 静默重置生成参数** | 只传 `--prompt` 更新文案，返回 `ok=true`，但 model/ratio/resolution 被打回默认（`seedream_5.0_lite · 1:1 · 2K`）。按 1:1 出四张整组构图全废 | **必须整组重传 `--model --ratio --resolution --count`**，改完 `node show` 回读 |
| **`node edit` 改标题不能带 `--mode`** | 报 `mode i2i has no references after merging prompt placeholders and ref` | 纯元信息更新**省略 `--mode`** |
| **`node edit` 要带子命令** | `node edit --node-id ...` 报 `A subcommand is required` | `node edit image / video / audio` |
| **节点 `resources` 不按时间排且留全部历史** | 直接取 `[0]` 拿到改动前的旧图，白测一轮亮度（实测帧一存 4 张、帧三存 7 张） | `sorted(res, key=lambda r: -(r.get('createdAt') or 0))[0]` |
| **`resource download` 的 id 是位置参数** | 写成 `--resource-id` 静默失败、零字节落盘 | `resource download <id> -o <file>` |
| **`resource download` 目标已存在会报错** | `The download destination already exists` | 先 `os.remove` 再下 |
| **`canvas create --name` 报错但画布已建成** | 报 `unrecognized option`，重试多出空画布，且 **CLI 没有 `canvas delete`** | 名字是**位置参数**：`canvas create "名称" --use`；返回嵌在 `data.project` |
| **视频时长字段叫 `durationSeconds`** | 读 `duration` 拿到 None，误判成参数没写进去 | 读 `durationSeconds` |
| **画布时间线节点导不出视频** | 状态 `success` 但产物是单张 PNG（抓最后一格）；`node quote` 报 `This node type does not support generation` | 用本地 ffmpeg 或剪映 |
| **`node quote` 对音频/视频节点返回空** | `items:[{}]`、`totalMaxCredit:None`，拿不到价格 | 只有图片节点能报价；音频/视频要跑一次才知道 |
| **建节点时从提示词抠标题** | `head -c 200 \| grep` 取到空串（第一行是前缀，正文在 200 字后），标题变成「帧 1 · · 9:16」 | **标题写死**，别从提示词里捞 |
| **`seedtts3` 不接受 `--scenario`** | 传了报错 | 要 `--scenario` 就用 `seed_audio_v1` |

## PIL / ffmpeg

| 坑 | 正解 |
|---|---|
| `im.crop(box).paste(...)` 改的是副本，原图没动 | 用 `im.paste(region, box)` |
| 楷体缺字（`✦ ✧ ▸ ▹ ・`）只画豆腐块**不报错** | 用 `getmask` 验；改用 ASCII 或中文标点 |
| `draw.text` 的 y 是行框顶，不是字面顶 | 按 bbox 算，别按 y 猜 |
| `textlength` 是前进宽度，绘制有 side bearing | 居中要**渲两版量 bbox 迭代** |
| `s.replace` 未匹配静默失败 | 每次都打印命中数 |
| `ffmpeg -q:a` 传成 int | 必须是字符串 `'2'` |
| Python f-string 表达式里含反斜杠 | 3.11 报 `SyntaxError`；先取值再格式化，或用 `%` |
| 手写嵌套 `if()` 包络 | 括号数不对只报 `Invalid chars ')'`；用键值对插值生成 + `assert` 平衡 |
| `silencedetect` 切句界 | 判据是**这段静音本身有多宽**（`b-a>=0.35`），不是「上一段静音结束→本段开始」（那量的是语音时长）。后者会把 0.06 秒换气当句界 |

## 量数据的口径

| 错 | 对 |
|---|---|
| `ImageStat.mean[0]` 当亮度 | 那是 **R 通道**，比亮度均值低 6–9 点，跨轮次不可比。用 **L 通道直方图加权** |
| 在混音里量环境声电平 | 旁白 −15 盖着环境声 −36，整片测永远 −15。**单独量环境轨** |
| 在片尾量环境声 | 那里在淡出，读出 −41～−50 全是假的。在**念白句间空隙**量 |
| 顿挫采样间隔 0.175 秒 | 那是**隔 4 帧**取样，量的是 4 帧位移。取**连续帧** |
| 固定像素框跨分辨率比锐度 | 720 和 1080 上同一框框住的是不同画面区域，得出的百分比是假的。按**相对坐标**裁同一块内容再归一化 |
| 用画面亮度判叠字 | 亮雪、城墙、窗光都 >225，会把探针读数全污染。**渲一版无字幕的做差**，或直接算区间是否首尾相接 |

## 节点删除是两步审批，一条命令删不掉

`node delete` 直接调会报 `This operation does not have the required approval`。要走：

```bash
UID=$(uuidgen | tr 'A-Z' 'a-z')          # 必填，且 confirm / delete / status 三步必须同一个
dreamina-canvas node delete confirm --project-id $PID --node-id a,b,c --update-id $UID \
  --format json --non-interactive --yes  # → 返回 deleteConfirmationToken，本身不删
dreamina-canvas node delete --project-id $PID --node-id a,b,c --update-id $UID \
  --delete-token <上一步的 token> --format json --non-interactive --yes   # 真删
```

`--update-id` 在 confirm 上是**必填**（不是省略自动生成）；token 有 `expiresAtMs`，隔久了要重新 confirm。
凭证 payload 里会列出这批要删的 node id，**执行前对一眼**，防批量误删。

## 环境

`~/.agents/skills/<名>` 软链到 `~/.workbuddy/skills/<名>`，
**但 `~/.workbuddy/skills/<名>` 有可能是一份独立拷贝，不是链到 `~/ai-skills`**
（2026-12-16 实测 `gushi-poem-video` 就是这样，inode 不同）。
那样改源仓完全不生效，且两边会悄悄分叉。**部署一律用软链**：

```bash
rm -rf ~/.workbuddy/skills/<名> && ln -s ~/ai-skills/<名> ~/.workbuddy/skills/<名>
```

验证：`stat -f "%N inode=%i" ~/ai-skills/<名>/scripts/*.py ~/.workbuddy/skills/<名>/scripts/*.py` 应同 inode。

`/tmp/` 下的素材重启即丢，实验产物要落到项目目录。
