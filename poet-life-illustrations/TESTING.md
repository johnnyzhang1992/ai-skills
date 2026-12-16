# 功能测试指引（给其它 agent）

这份文档用来在**另一个 agent / 会话**里验证 `poet-life-illustrations` 的技能功能是否完好。全部用例只跑本地脚本，**不生图、不联网、不改动交付稿**。命令都已在 2026-11-09 逐条跑通。

前提：技能目录可访问，`.venv` 已装好。所有输出写 `/tmp`，不碰 `build/` 里的成稿。

```bash
export SK=/Users/johnnyzhang/.workbuddy/skills/poet-life-illustrations
cd "$SK"
```

## T0 · 环境自检

```bash
.venv/bin/python -c "import sys,PIL,yaml; print(sys.version.split()[0], 'Pillow', PIL.__version__, 'PyYAML', yaml.__version__)"
for f in "/System/Library/Fonts/Hiragino Sans GB.ttc" "/System/Library/Fonts/Supplemental/Songti.ttc"; do [ -f "$f" ] && echo "OK $f" || echo "MISS $f"; done
```

预期：Python ≥3.11、Pillow ≥10、PyYAML ≥6，两个字体都 `OK`。字体是 macOS 系统路径，换机器要改 `scripts/compose_comic.py` 的 `FONT_*` 常量。

## T1 · 文案门禁

```bash
.venv/bin/python -m scripts.compose_comic examples/da-li-shi-cai-zi-comic/pages.yaml --check
echo "exit=$?"
```

预期末行 `10 页 / 40 格，问题 0 处`，`exit=0`。注意 `exit` 要直接跟命令取，别接管道后再取。

全量基线（45 个示例都应 0 问题）：

```bash
for f in examples/*/pages.yaml; do
  out=$(.venv/bin/python -m scripts.compose_comic "$f" --check 2>&1); code=$?
  printf "%-28s exit=%-2s %s\n" "$(basename $(dirname "$f"))" "$code" "$(echo "$out" | tail -1)"
done
```

**别一次跑完 45 套**：2026-11-12 实测，一条命令连跑 20 套以上会被 SIGTERM（exit 137），分批 8–13 套跑稳定。也可用 `ls -d examples/*/pages.yaml | sed -n '1,12p'` 切片。

失败含义：正文 >3 行（正好 3 行只标「贴边」，不算失败）、页标题超宽、格数 ≠4、缺 `scene`、清单页名句折行 >2 行／篇名超宽／栏数不在 2–4／帧数不在 2–5；`dense` 清单页只在写了 `closing` 时另查收束文字行数与收束区高度。`--check` 只管排字，**不校验史实，也不查名句字数**（≤16 字是制作约定）。

## T2 · 占位版式（灰块）

```bash
mkdir -p /tmp/pli-smoke /tmp/pli-real /tmp/pli-compat
.venv/bin/python -m scripts.compose_comic examples/da-li-shi-cai-zi-comic/pages.yaml --pages p8 --out /tmp/pli-smoke
.venv/bin/python -c "from PIL import Image; print(Image.open('/tmp/pli-smoke/08_p8.png').size)"
```

预期：`/tmp/pli-smoke/08_p8.png  插画缺 4`，尺寸 `(1080, 1440)`。`examples/` 下没有 `panels/`，灰块是**预期行为**，不是失败。

## T3 · 一人一页的姓名胶囊（新增字段 `person`）

打开 `/tmp/pli-smoke/08_p8.png` 看页头，右上角应是：

```text
[耿湋]  河东 · 括图书使 ｜ 08 / 10
```

深蓝底白字姓名胶囊在最左，籍贯／官职是 22 号灰字，页码最右，三者不重叠，左侧大标题「古道无人行，秋风动禾黍」不与胶囊相撞。

配套检查：`examples/da-li-shi-cai-zi-comic/pages.yaml` 十页应各有 `person`，依次为卢纶、吉中孚、韩翃、钱起、司空曙、苗发、崔峒、耿湋、夏侯审、李端。缺了哪一页，那页右上角就只有籍贯官职，读者不知道写的是谁。

## T4 · 代表作清单页（2 栏 / 3 栏）

```bash
.venv/bin/python -m scripts.compose_comic examples/zhang-ji-wang-jian-comic/pages.yaml --pages p9 --out /tmp/pli-smoke
```

预期输出 `09_p9.png  插画缺 4`。打开看：两栏「孟郊 · 寒」9 条／「贾岛 · 瘦」9 条等高、底部对齐，栏标与右侧体裁小注不重叠，每条名句一行内且以句号结尾。三栏样例看 `examples/he-zhizhang-comic/pages.yaml` 的 p9（6/6/6）。

清单页是**可选**的，不是每套必备——短套与一人一页的套可以没有。

### T4b · 少而完整版（`dense: true`）

```bash
for s in dai-shu-lun gu-kuang liu-chang-qing li-yi; do
  .venv/bin/python -m scripts.compose_comic examples/${s}-comic/pages.yaml --check | tail -4
done
```

预期：四套都 0 问题，每首诗句报「2 行」，行高 200px，末尾报「无收束段，清单铺到 1264px，页底留 132px」。打开成稿看：顶部横带更高，两栏各三首、每首两行全篇且字号放大，没有收束说明段，页脚不出现 `sources.md`。旧套（不带 `dense`）跑 T4 结果必须完全不变。

## T5 · 真实插画合成 + 字节级回归

```bash
P="$SK/build/da-li-shi-cai-zi/comic/panels"
.venv/bin/python -m scripts.compose_comic build/da-li-shi-cai-zi/comic/pages.yaml \
  --pages p8 --out /tmp/pli-real --panels "$P"
A=$(md5 -q /tmp/pli-real/08_p8.png); B=$(md5 -q build/da-li-shi-cai-zi/comic/08_p8.png)
echo "$A / $B"; [ "$A" = "$B" ] && echo "PASS 回归一致" || echo "FAIL 输出与交付稿不一致"
```

预期：`插画缺 0`，两个 md5 相同。合成是确定性的（无随机、无时间戳），只要数据、插画、脚本不变，字节就该一致。`--out` + `--panels` 是重跑不覆盖交付稿的标准做法。

## T6 · 封面

```bash
P="$SK/build/da-li-shi-cai-zi/comic/panels"
.venv/bin/python -m scripts.compose_comic build/da-li-shi-cai-zi/comic/pages.yaml \
  --cover --out /tmp/pli-real --panels "$P"
.venv/bin/python -c "from PIL import Image; print('cover', Image.open('/tmp/pli-real/00_cover.png').size)"
```

预期：`cover: /tmp/pli-real/00_cover.png`、尺寸 `(1080, 1440)`，标题／副题／底部四个标签完整。

**别误测**：脚本只把 `panels/cover.png` 铺成封面，**不负责裁水印**。竖版原图要先用 `ImageGen` 出 `1024×1536`，再 PIL 裁 `(0,80,1024,1445)` 存成 `panels/cover.png`。横版原图裁 3:4 会切掉两侧人物。

## T7 · 接触表

```bash
P="$SK/build/da-li-shi-cai-zi/comic/panels"
.venv/bin/python -m scripts.qc_grid "$P" --cols 4 --thumb 240 --out /tmp/pli-smoke/qc-grid.png
```

预期输出 `960×3200 共 40 张`，编号按 `01.1 … 10.4` 自然序（`p10` 不排在 `p2` 前），`cover.png` 被排除。

## T8 · 向后兼容（无 `person` 的旧套）

```bash
Q="$SK/build/zhang-ji-wang-jian/comic/panels"
.venv/bin/python -m scripts.compose_comic build/zhang-ji-wang-jian/comic/pages.yaml \
  --pages p1 --out /tmp/pli-compat --panels "$Q" >/dev/null 2>&1
C=$(md5 -q /tmp/pli-compat/01_p1.png); D=$(md5 -q build/zhang-ji-wang-jian/comic/01_p1.png)
echo "$C / $D"; [ "$C" = "$D" ] && echo "PASS 旧套渲染不变" || echo "FAIL 旧套被改动"
```

预期两个 md5 相同。`person` 是可选字段，缺省时 `draw_page_title` 走原逻辑，前面 25 套不受影响。

## T9 · 出图预算与拼版切片（2026-11-09 新增）

零依赖，用脚本造一张 2×2 纯色夹具即可，不需要出图：

```bash
# T9a 预算表
.venv/bin/python -m scripts.plan_images examples/da-li-shi-cai-zi-comic/pages.yaml | head -4

# T9b 造夹具并切片
.venv/bin/python -c "
from PIL import Image, ImageDraw
im=Image.new('RGB',(1536,1024),'white'); d=ImageDraw.Draw(im)
for (x,y,c) in [(0,0,(210,90,80)),(768,0,(80,140,200)),(0,512,(90,160,110)),(768,512,(220,190,90))]:
    d.rectangle((x,y,x+767,y+511),fill=c)
im.save('/tmp/pli-smoke/fake-sheet.png')
"
.venv/bin/python -m scripts.slice_sheet /tmp/pli-smoke/fake-sheet.png --page pT --out /tmp/pli-smoke/sliced
.venv/bin/python -c "
from PIL import Image
for i in range(1,5):
    im=Image.open(f'/tmp/pli-smoke/sliced/pT_{i}.png'); print(f'pT_{i}', im.size, im.getpixel((10,10)))
"
```

预期：T9a 输出 `模式 A … 41 张` / `模式 B … 11 张（省 30 张，-73%）`；T9b 切出 4 张 `826×563`，四张左上角颜色依次为红／蓝／绿／黄——证明 2×2 分割没串位，且补边尺寸正好抵消合成器的 `_trim_watermark`。

端到端（可选，需要一张真实拼版图）：

```bash
.venv/bin/python -m scripts.slice_sheet <拼版图.png> --page p8 --out /tmp/pli-slice/panels
.venv/bin/python -m scripts.compose_comic build/da-li-shi-cai-zi/comic/pages.yaml \
  --pages p8 --out /tmp/pli-slice --panels /tmp/pli-slice/panels
```

预期 `插画缺 0`，四格内容各自完整、右下角无平台水印。完整 SOP 与回退条件见 `references/image-budget.md`。

## 验收表模板

| 用例 | 功能 | 结果 | 备注 |
|---|---|---|---|
| T0 | 环境 / 字体 |  |  |
| T1 | `--check` 门禁（单套 + 45 套全量，分批跑） |  |  |
| T2 | 占位版式 1080×1440、灰块 |  |  |
| T3 | `person` 姓名胶囊 |  | 目视 |
| T4 | `layout: works` 2 栏 / 3 栏 |  | 目视 |
| T5 | 真实插画合成 + 回归 md5 |  |  |
| T6 | `--cover` 封面 |  |  |
| T7 | `qc_grid` 接触表 |  |  |
| T8 | 旧套向后兼容 md5 |  |  |
| T9 | `plan_images` 预算 / `slice_sheet` 2×2 切片 |  |  |

## 可直接贴给其它 agent 的测试提示词

> 你是测试 agent。技能在 `/Users/johnnyzhang/.workbuddy/skills/poet-life-illustrations`，先读 `SKILL.md` 和 `TESTING.md`。
>
> 按 TESTING.md 的 T0–T9 逐条执行，**不要生成任何插画、不要联网、不要修改 `scripts/` 下任何代码、不要覆盖 `build/` 里的交付稿**（所有输出用 `--out /tmp/...`）。T3、T4 需要打开图片目视确认版式，其余用命令输出与 md5 判定；T9 用纯色夹具，不要调 ImageGen。
>
> 逐条记录「命令 / 实际输出 / 预期 / 是否通过」，最后填一张验收表，把失败项的命令与报错原文列出来。若某项失败，只报告，不要自行修脚本或改数据。
>
> 另外回答四个问题：① 这套技能当前支持哪几种成稿形态（单人传／合册／一人一页）？② `person` 字段缺省时旧套会变吗，证据是什么？③ 封面的竖版生成与裁切由谁负责，脚本管不管？④ 8 页正文的套在模式 A 与模式 B 下各要出多少张，`slice_sheet.py` 为什么不用改合成脚本？

## 故障速查

| 现象 | 原因 / 处理 |
|---|---|
| `字体缺失`、中文变方块 | `FONT_*` 是 macOS 系统路径；换机器改 `scripts/compose_comic.py` 常量，不要生成乱码 |
| 退出码 137 / SIGKILL | 一次合成太多页或一次复制十几张大图；拆成 1–2 页一批，归档用单个 Python 进程 |
| 封面两侧人物被切 | 用了横版原图或做了放大居中裁切；必须竖版 1024×1536 生成、保留横向全宽 |
| 画面出现「插画待出」灰块 | 预期行为，`panels/` 缺图时自动占位 |
| 空白纸面长出字或竖排假字 | prompt 要否定到笔画级；纯静物格删掉全部人物锚点（否则会自己长出书童） |
| 群像人数 12–14、十张脸一样 | 用「十人并排一条横线 + 从左到右逐位点名」，并先写关系约束「十张脸各不相同」；人数必须数完再定稿 |
| `--check` 报标题超宽 | 加了 `person` 胶囊后标题余量变小，压短标题或 `kicker` |
| 封面右下角有平台水印 | 裁切 y 上限用 1445（原图 1536），脚本不裁水印 |

## 能力边界（别误测）

- 脚本**不**生成插画、**不**裁封面、**不**在画面里写中文、**不**自动发布。
- `--check` 只查排字，不校验史实、不检查引文是否准确。
- 史实考据、生卒异说、笔记传闻的可信度全在 `sources.md`，由人（或主 agent）负责。
- 非 macOS 环境需自备中文字体并改常量；`.venv` 依赖只有 `PyYAML>=6` 与 `Pillow>=10`。

## 当前基线（2026-11-20）

- `examples/` 下 45 个 `pages.yaml` 全部 `--check` 通过，0 处问题（2026-11-20 新增陆游册后分四批重跑；一条命令连跑 20 套以上会 SIGTERM）。
- `build/` 现有 21 套带完整 `panels/`：`da-li-shi-cai-zi`（10 页正文 + 封面，含 `person`）、`jiao-han-dao-shou`、`zhang-ji-wang-jian`（两栏清单页）、`li-he`、`he-zhizhang`、`li-bai`、`wei-ying-wu`、`zhang-jiuling`、`yi-shou-ya-quan-chang`（模式 B 拼版切片 + 1 张混用补格）、`wen-ting-yun`（模式 B + 诗词两栏清单页，零返工）、`wan-tang-xie-shi`（模式 B + 合论页 + 十八句清单页，零返工）、`bian-sai-san-jia`（模式 B 合册 + 三栏清单页）、`shi-seng-bai-hua`（模式 B + 僧人角色卡例外）、`wei-zhuang`（模式 B 静物为主整本 + 诗词两栏清单页，零返工）、`cui-hao`（模式 B + 串场预警靠改 scene 消掉，零返工）、`lang-shi-yuan`（3 页短套：正文 3 页、无清单页，4 张出图）、`dai-shu-lun`／`gu-kuang`（5 页 + 六首全诗 dense 清单页）、`liu-chang-qing`（6 页 + 六首全诗 dense 清单页）、`li-yi`（7 页 + 六首全诗 dense 清单页，封面首次超时后补出一次即成）、`su-shi`（宋线第一套：8 页正文 + 诗词双栏 dense 清单 + 封面 = 10 张成稿，10 张出图，p1 因胡须缺失重出 1 张）、`ouyang-xiu`（宋线第二套／八大家单人系列：8 页正文 + 文／诗词双栏 dense 清单 + 封面 = 10 张成稿，9 张出图，p1 因幞头与短须缺失重出 1 张）、`su-xun`（宋线第三套：材料中等，6 页正文 + 古文双栏 dense 清单 + 封面 = 8 张成稿，7 张出图；老泉归属与辨奸论归属有争议，正文不写）、`su-zhe`（宋线第四套／三苏收官：8 页正文 + 文／诗词双栏 dense 清单 + 封面 = 10 张成稿，9 张出图；兄弟同框需方圆脸沉静眼青灰幞头 vs 长脸上挑眼赭褐东坡巾区分，p1 因须缺失重出 1 张）、`wang-an-shi`（宋线第五套：8 页正文 + 诗词双栏 dense 清单 + 封面 = 10 张成稿，9 张出图；变法只写名目与争议不作定论，p7 明妃曲妇人幼态重出 1 张）、`zeng-gong`（宋线第六套／八大家单人系列收官：材料中等，6 页正文 + 古文／诗双栏 dense 清单 + 封面 = 8 张成稿，7 张出图；主角长方端正脸浓眉沉静须、软脚幞头，与王安石偏长瘦脸锐目区分，封面因长须显老重出 1 张）、`li-qing-zhao`（宋线第七套／第一位女性主角：8 页正文 + 词双栏 dense 清单 + 封面 = 10 张成稿，9 张出图，零返工；女性年龄线分少女／少妇／中年／晚年四段，一律「已婚妇人发髻全拢成大髻、不要双丫髻、眼角细纹、非幼态」，少女期只写体格；p2_1 与 p8_3 放大验证成年与老少区分）、`lu-you`（宋线第八套／知名度序第二位：8 页正文 + 诗词双栏 dense 清单 + 封面 = 10 张成稿，9 张出图，零返工；偏长清癯脸浓眉沉毅、三绺短须、软脚幞头，南郑从军页加戎装，晚年花白须；p5_2 陆游与范成大、p8_2 陆游与辛弃疾两处同框脸与衣冠明显不同）。
- `scripts/compose_comic.py` 2026-11-08 新增可选 `person` 字段（页头姓名胶囊）；`--check` 同步扣减胶囊宽度。
- `SKILL.md` 2026-11-09 重写：修正过时的「默认 7 页 + 必有清单页」描述，补合册／一人一页／竖版封面／稳定风格头／分批合成，加「出图模式」与「省 token 规范」两节。
- 2026-11-09 新增 `scripts/plan_images.py`（出图预算 + 拼版场景段）与 `scripts/slice_sheet.py`（2×2 拼版切片），实测 8 页套从 33 张降到 9 张。方案与实测结论见 `references/image-budget.md`。
- 2026-11-13 新增清单页 `dense` 模式（可选 `frieze_h` / `work_size` / `quote_size` / `quote_leading` / `row_height` / `closing`）；不带 `dense` 的旧册版式与 `--check` 输出保持不变。顾况、戴叔伦、刘长卿、李益四册末页改为「每栏三首、绝句录全篇」，只重排文字、未重新出图。同日按用户意见删掉收束说明段（`closing` 降为可选备用）、放大字号并把行高铺开，页脚不再出现 `sources.md`。
- 2026-11-15 宋线第一套 `su-shi` 落盘：年份可写、豪放派标为明清追认、政事与诗分开，8 页正文里 6 页仕历与诗、2 页词，清单页走诗词双栏 `dense`（诗录全篇、词取连续关键句）。同日修 `scripts/slice_sheet.py` 的 `_pad_for_trim()`：补边改米白纸底填充，不再复制边缘像素拉伸，消掉拼版分割线附近的黑带与彩色色条；旧册成稿不受影响。`references/comic-guide.md` 第十节新增两条踩坑记录。
- 完整制作规则与 40+ 条踩坑记录在 `references/comic-guide.md`；本文件只管**验收功能是否还活着**。
