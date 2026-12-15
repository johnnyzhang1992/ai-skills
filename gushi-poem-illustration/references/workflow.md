# 即梦图生图工作流

## 前置

即梦 CLI 为 `dreamina-canvas`，装在 `~/.local/bin`。生成前确认已登录：

```bash
dreamina-canvas auth account --format json
dreamina-canvas canvas current --format json
```

未登录时按即梦 Skill 的认证流程走，不要在本技能里另起一套。

## 上传风格锚点

按选定风格取锚点：绘本风用 `assets/风格锚点.jpg`，数字风景风用 `assets/风格锚点-数字风景.jpg`。上传到当前画布，记下返回的 resourceId：

```bash
dreamina-canvas resource upload \
  --project-id '<画布ID>' \
  --file '<路径>/assets/风格锚点.jpg' \
  --format json
```

返回里取 `data.resourceId`。同一次创作复用这个 ID，不必每张重传。

## 建画布与改标题的两个坑（2026-12-15）

**`canvas create` 的名字是位置参数，不是 `--name`。** 写成 `--name "x"` 会报
`The request parameters are invalid / unrecognized option`——而且**画布已经建好了**，
重试就多出两个空画布，且 CLI 没有 `canvas delete`，只能留着。

```bash
dreamina-canvas canvas create "逢雪宿芙蓉山主人·配图" --use --format json --non-interactive
```

返回嵌在 `data.project` 里，不是 `data` 顶层：取 `data.project.projectId`。

**纯改标题不要带 `--mode`。** `node edit image --mode i2i --title ...` 会报
`mode i2i has no references after merging prompt placeholders and ref; at least one
reference is required`——因为 `--mode` 一出现就当成要重写生成配置，于是要求 `--ref`。
帮助里写了「**纯元信息更新或清空生成配置无需传入**」。改标题、改标签一律省略 `--mode`：

```bash
dreamina-canvas node edit image --node-id <node> --project-id <pid> --title "帧 3 · 柴门闻犬吠 · 9:16 · 待生成" \
  --format json --non-interactive
```

**建节点时别用 `head -c 200 | grep -o` 从提示词里抠标题**——提示词第一行是前缀，
诗句在 200 字之后，取到空串，标题就成了「帧 1 · · 9:16 · 待生成」。标题自己写死。

## ⚠ `node edit image` 会把生成参数打回默认（2026-12-15，差点整组白出）

只传 `--prompt` + `--ref` 去更新提示词，返回 `ok=true`，**但 `model` / `ratio` /
`resolution` 被重置成默认值**：`seedream_5.0_lite · 1:1 · 2K`。
建节点时明明是 `seedream_5.5 · 9:16 · 1.5K`，一次 edit 就没了，而且不报错。
按 1:1 出四张，整组构图全废。

**规矩：edit 必须把 `--model --ratio --resolution --count` 一起重传，改完必须 `node show` 回读核对。**

```bash
dreamina-canvas node edit image --node-id <node> --project-id <pid> \
  --mode i2i --model seedream_5.5 --ratio 9:16 --resolution 1.5K --count 1 \
  --ref res:<锚点> --prompt "$(cat f3-prompt.txt)" --format json --non-interactive

# 回读（字段是 references，不是 refs）
dreamina-canvas node show --node-id <node> --project-id <pid> --format json | python3 -c "
import sys,json; g=json.load(sys.stdin)['data']['nodes'][0]['node']['generation']
print(g['model'], g['ratio'], g['resolution'], [x['id'][:8] for x in g.get('references',[])])"
```

## 单张生成

```bash
dreamina-canvas node create image \
  --project-id '<画布ID>' \
  --title '<短标题>' \
  --mode i2i \
  --model seedream_5.5 \
  --ref res:<风格锚点resourceId> \
  --ratio 9:16 \
  --resolution 1.5K \
  --count 1 \
  --prompt '<完整提示词>' \
  --run --non-interactive --format json
```

重点：
- `--mode i2i` 加 `--ref res:xxx`，这是风格贴合的关键。只写文生图会飘。
- `--ref` 可以重复传，一次挂多张参考图。要锁人物时同时传风格图和人物图：`--ref res:风格锚点 --ref res:人物全身 --ref res:人物近景`。
- `--resolution 1.5K` 是 seedream_5.5 默认值且非 VIP，够用省积分。2K/3K 属 VIP，除非用户明确要高分辨率，否则不用。
- 一句一图，`--count 1`，每张单独建节点，方便画布上对比和局部重做。
- 返回的 `data.submission.submitId` 要留好，等待时用它。

## ⚠ 下载前必须按 `createdAt` 排序取最新

节点 `resources` 数组**不按时间排**，而且**每次重出都留着历史**
（实测帧一存 4 张、帧三存 7 张）。直接取 `resources[0]` 会拿到旧图——
2026-12-15 就这么下过改动前的版本，白测一轮亮度。

```python
res = sorted(node['resources'], key=lambda r: -(r.get('createdAt') or 0))
rid = res[0]['resourceId']
```

同理 `generation` 里的引用字段叫 **`references`**（不是 `refs`），
`resource download` 的 **resource-id 是位置参数**、输出用 `-o`，
写成 `--resource-id` 会静默失败、一个字节都不落盘。

## 等待与下载

```bash
dreamina-canvas operation wait '<submitId>' \
  --project-id '<画布ID>' --format json

dreamina-canvas resource download '<resourceId>' \
  --project-id '<画布ID>' \
  --output '<本地路径.png>' --format json
```

`operation wait` 返回 `state: succeeded` 才算完成，提交受理不等于出图。下载后按需检查图片内容。

## Prompt 前缀

不要在这里现写。四条支线加四个变体的前缀，全部移到了 **`references/prompt-prefixes.md`**，八条都是出过图的，带变体开关与拼装规则，那边一份、这里一份必然对不上。

这里只留两条格式约束：

- 一组只用一个前缀，一字不改；变体也只改色调与光源那几句。
- 前缀约 200 字，帧内容 400 到 600 字，拼起来 600 到 900 字。

帧内容按三层写：近景谁在做什么（含手上的活与器物）／中远景环境（分层点名）／这句诗的情绪落点。有感知动词时把感知者写进近景。示例（采莲曲第四句，观者版）：

```
画面内容：近景岸边柳树下，一位头裹布巾、身着粗布衣的男子背对观者蹲坐在岩石上，
一手搭在膝上，侧耳望向荷塘，神情若有所悟；中远景是大片荷塘，荷叶荷花层层叠叠，
看不见采莲女，只在花叶深处隐约露出一叶小舟的轮廓与几处轻轻晃动的花梗，
水面漾开一圈涟漪，仿佛刚听见歌声才发觉花里有人。观者清晰，采莲女朦胧含蓄，
整体安静有余味。
```

写画面内容时按三个层次写：近景谁来做什么、中远景环境、这句诗的情绪落点。有感知动词时把感知者明确写进近景。

## 积分

seedream_5.5 在 2K、9:16、单张时实测每张约 6 积分（2026-12-08）。1.5K 是模型默认且非 VIP，积分应更低，以提交回执的 `data.quote.maxCredits` 为准。需要用户批准时按即梦 Skill 的积分流程处理，不要自行放行。

## 提示词长度

实测：600 到 1000 字都能正常提交，1016 字也过了。曾有一次 900 字左右被拒（error code 1, The request could not be completed），事后重发同一段即可成功，属于偶发故障，不是长度限制。

写长场景时先按 600 字收一遍。九宫格、四格这类拼图，共同的锚点只描述一次，别每格重复，能省掉三分之一篇幅。

## 出图纪律（积分是一次一扣的）

每提交一次就扣 4 积分（1.5K，seedream 5.5），失败也白等一轮。出图前把下面几条过一遍，能省掉大半试错。

1. **先定方案，再一次成型。** 脚本、提示词、布局、比例都定死再提交。不要抱着“先出一版看看”的心态连着试。
2. **分镜板每组最多出一张。** 九宫格、四格、五格这类拼图，只用来看构图与色调，看一次就够。不要为了调一个细节反复重出，细节留给单帧。
3. **提交前四项自检。** 提示词 600 到 900 字；参考图已上传且 id 正确；比例与分辨率对；脚本用户已确认。详细清单见 `references/acceptance-checklist.md`。
4. **绝不用占位提示词试接口。** 拿“测试”两个字提交也会扣满 4 分。排查提交问题去查长度和参数，不要拿真金白银试。
5. **失败先看原因。** error code 1 多半是提示词过长，先算字数再提交，别原样重试。
6. **成片另算，别在图上下刀。** 六帧齐了以后走合成那条线（`references/video-assembly.md`）：1.5 秒一张、0.3 秒溶解、前半段推后半段拉、环境声本地合成、末帧当封面。这些都不占积分，改一版几十秒的事。

## 积分实测（2026-12-08）

| 动作 | 积分 |
|---|---|
| 单帧出图（1.5K，seedream 5.5，i2i） | 4 |
| 六格分镜板（同样 count=1） | 4 |
| TTS 一句（Seed TTS 3.0） | 2 |
| 视频节点 | 按模型与时长报价，`--credit-ceiling` 先卡住 |
