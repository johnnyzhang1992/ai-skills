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
| **`assemble.py` 两个参数单位不同** | `--narr file:250` 是**毫秒**，`--layer file@4.01:7.79` 是**秒**。照 narr 的习惯给 layer 传毫秒（@4010:7790），enable 恒假，**字幕层静默消失**，画面干净得看不出漏了 |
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

**assemble.py 给带音轨的视频段配旁白时两处索引／转义 bug（2026-12-17《商山早行》实测）**：
① duck 包络 `volume={expr}` 里的 `if(lt(t,0.0),...)` 逗号被 ffmpeg 当成滤镜分隔符，报 `No such filter: '0.0)'`。表达式必须用单引号裹住：`volume=eval=frame:volume='{expr}'`。纯 PNG 输入时包络退化成常数、不带逗号，所以这个坑以前一直没暴露。
② 视频段自带音频流就在 `[i:a]`，脚本却写成 `[n_pic+vi:a]`，报 `Invalid file index`；环境声入口 `ai = n_pic + vi` 同理要改成 `ai = n_pic`。两处都已修在 `scripts/assemble.py`。另外旁白从 0 秒起会让包络首段除零，起点给 `:300`（0.3 秒）即可，音频开头本来就是静音，听感无差。

**assemble.py 带封面+尾帧 PNG 时音频被截断／声轨错位（2026-12-17 二修）**：
① 脚本把 amb 的 `-i` 追加在 narr 之后、却按 amb 在 narr 之前的索引引用，导致 **amb 与 narr 实际互换**（上一版成片里旁白被当环境声压低、风声按旁白处理）。修法：amb 的 `ins += ['-i', a.amb]` 必须写在 narr 的 `-i` 循环之前。
② `amix=inputs=N:duration=first` 的第一路是视频段自带的静音音轨（只到最后一帧 F6 结束 20.35s），而总片长 23.35s（尾帧 PNG 时长更长）——音轨被截到 20.4s，尾帧段没声。改 `duration=longest` 再 `atrim=0:TOTAL`。以后每加一段 PNG 头/尾都要量 `ffprobe stream=duration` 核对音视频等长。
③ 封面（带字 PNG）和尾帧全文卡都是 **纯静止**，别塞进 zoompan；否则字被重采样发糊。只有六帧视频段带推拉。

## 写临时分析脚本时的两个 Python 坑

这两个坑不是技能代码的问题，是**临时量数据脚本**反复撞的（2026-12-16/17 各撞过三次）。

### ① venv 里没有 numpy，也别去装它

六个技能的脚本**一行 numpy 都没用**（`grep -rn 'numpy\|np\.' --include='*.py' ~/ai-skills` → 0 命中）。
像素统计全靠 PIL 自己的批量接口：

```python
from PIL import Image, ImageStat
st = ImageStat.Stat(im)           # 通道均值
h  = im.convert('L').histogram()  # 直方图，算亮度/纯白占比/句界变化
```

这已经是 C 层运算，**不需要 numpy 也快得很**。往 `requirements.txt` 加 numpy
是凭空多一个 30 MB 依赖还没人用。

真需要逐像素矩阵（比如算两帧差异图），用 PIL 自带的：

```python
from PIL import ImageChops
d = ImageChops.difference(a, b).convert('L')
h = d.histogram()
changed = sum(h[12:]) / (d.size[0] * d.size[1]) * 100   # 变化 >12 的像素占比
```

### ② Python 3.11 的 f-string 里不能含反斜杠

正则几乎必带 `\d` `\s`，所以这个坑一写测量脚本就撞。**3.12 才放开**，当前 venv 是 3.11。

```python
# ✗ SyntaxError: f-string expression part cannot include a backslash
print(f"  年份：{re.findall(r'\d{4}', t)}")

# ✓ 把表达式挪出 f-string
yrs = re.findall(r'\d{4}', t)
print(f"  年份：{yrs}")
```

同理 `\n` 也不能直接写在花括号里，先 `nl = chr(10)` 或提前算好。
### 时间戳核对要比到「节点最新产物」，只比本地文件会漏

上一条给了 `stat` 核对，我照着查「`cover/`、`base/` 是否晚于 `frames/`」——通过了，
于是宣布《野望》定稿。

用户下一句是：**「帧三你用的是最新生成的图片吗？」**

一查节点：f3 有 **21:15 的新产物**（面部已修好），我本地用的还是 **20:57 的旧图**。
**我那条核对根本没想到要拿本地文件去比节点。**

用户在画布上顺手多点了一下重跑某帧，是再正常不过的操作；
我不重新下载，就会把旧图当定稿烘进封面、尾帧和成片。

**完整核对要两层，缺一不可：**

```
① 节点 → 本地：每个 frame 节点最新 resource 的 createdAt
   是否晚于本地同名文件（差 >1 分钟就该重下）
② 本地内部：cover/ 与 base/ 是否晚于它们引用的 frames/
```

①的脚本形态（逐节点 `node show` 取 `resources[-1].createdAt` 比 `os.path.getmtime`）
比手工 `stat` 可靠，因为**节点侧的时间在本地文件系统里根本不存在**。

> 只做 ② 会漏 ①，而 ① 覆盖的恰恰是最常见的场景。
> 同理：**任何"我从某处取过数据"的产物，都要回头确认源头有没有变过。**

### 重出某一帧后，引用它的封面/尾帧必须一起重做

2026-12-17《野望》：f4 因诗人袍色错重出，我重压了 `build/f4.png`、重新合成了成片，
**唯独没重做封面** —— 而封面正是拿 f4 当底图烘的。结果成片首屏还是旧图。

用户一眼看出「封面用的图不对吧，不是最新的」。

**封面与尾帧是"烘进图里"的，不是合成时动态引用的**，所以源图一换它们就过期。

**合成前跑一次时间戳核对**（比记性可靠）：

```bash
stat -f "  %Sm  %N" -t "%H:%M" frames/f*.png cover/封面.png base/尾帧.png final/*.mp4
```

**任何 `cover/` 或 `base/` 文件的时间早于它所引用的 `frames/`，就是过期了。**
上面这个例子就是 封面 20:51 < f4 20:57，一眼看穿。

依赖关系要记牢：

| 产物 | 引用的源 | 源重出后必须 |
|---|---|---|
| `cover/封面.png` | 用户选定的那一帧 | 重做（含 3:4 版） |
| `base/尾帧.png` | 用户选定的那一帧 | 重做 |
| `build/fN.png` | `frames/fN.png` | 重压暗 |
| `final/*.mp4` | 以上全部 | 重合成 |

> 同型坑（技能已记）：封面诗句改字后必须重合成 —— 因为封面有**两个出口**
> （片头首屏 ＋ 平台 `attached_pic`），重做封面等于改了首屏内容。
> 这条是它的镜像：**改帧等于改封面**。

### 回读校验会「通过」，却什么都没验到

2026-12-17《山中雪后》：改了 `拼提示词.py` 给基线帧加两条硬要求，
**没重跑脚本**就推送，结果推的是旧文本。

更麻烦的是我随后做了回读：

```
回读：提示词一致=True
```

**这个 `True` 是假的**——比较的是「节点 vs 磁盘上的旧 `f0-baseline.txt`」，
两边都是旧的，当然一致。**回读只能证明「节点＝文件」，不能证明「文件＝你想改成的样子」。**

**规则：改完拼装脚本，推送前必须**

```bash
python3 拼提示词.py                            # 1. 先重跑，生成新 txt
grep -c '这次新加的那句关键词' fN-prompt.txt     # 2. 验新内容真进了文件（≥1）
# 3. 再推送，再回读
```

第 2 步是关键：**用本次改动引入的关键词去 grep**，而不是比长度。
还有个更省事的警觉信号：**加了 180 字而长度没变，就是没重跑。**

### 顺带：自己写的补丁脚本也会吞掉改动

同一轮里我给 `pitfalls.md` 打补丁，`else` 分支已经 `open(p,'a').write(add)` 追加了，
函数末尾又 `open(p,'w').write(s)` 用**未修改的 `s`** 覆写回去——改动被吞，
git 报 `nothing to commit` 才发现。

**写文件补丁脚本时，分支里改完 `s` 再统一写，不要在分支里直接落盘。**
判断标准：脚本跑完要有**第二个进程视角**去核实（`git status` 或 `grep`），
不能只看脚本自己 print 的「✓ 已改」。


## 发布物料里的史实出处，同样不许凭印象（2026-12-18《次北固山下》）

出图、旁白都核对了，结果**发布文案里翻车**：写「张说题政事堂」的出处时，
顺手编了个书名《集贤殿书院所进品目》——查无此书。正确出处是
**殷璠《河岳英灵集》序**：「张燕公手题政事堂，每示能文，令为楷式。」

**规律：越靠近"收尾"的材料越容易裸写。** 分镜、旁白有 check 脚本兜着，
发布文案/简介/标题钩子里的典故、书名、引文没有任何机器检查，全凭手感——
而收尾时人（和模型）最想快。

**规矩**：
1. 物料里每一处「书名＋引文」，交稿前 grep 一遍记忆之外的来源（技能 references、
   项目数据文件），查不到出处的**要么删掉典故，要么标「传为」降调**
2. 标题备选里用典（"宰相题壁"这类），出处必须写进表格第三列，
   逼自己当场核实而不是发布后被评论区纠正
3. 与出图同一句话：**别信"我记得"，去查**。诗人传数据文件（`王维-数据.md`
   的考据注意清单）就是这个机制，视频发布物料需要同等对待


## i2v 不遵守"行进方向"，朝向明确的载体会倒着走（2026-12-19《秋思》v1）

静态图里马头朝左，提示词写"牛车一步步前行"，出片车却朝右滑——**马是被拖着倒退的**。
视频模型对"前行/走远"这类相对画面方向的说法基本不解析，只照着"该有运动"去推。
**改法：朝向明确的载体（车、船、骑马人）宁可写静止**——"篷车停在路边不动，
马低头甩尾跺蹄，车轮不滚动"，动感交给行人、落叶、幌子这些无方向元素。
真需要车马移动，用首尾帧把起止构图钉死（f3→f4 的马渐远就是这么成的）。


## i2v 下载件"声明帧率≠实际帧率"，xfade 图偶发死锁（2026-12-19《秋思》v1）

同一张画布下的 i2v 产物，有的 r_frame_rate=60/1 而实际只有 24fps 稀疏帧
（avg_frame_rate 24.1、time_base 1/15360）。喂进 assemble.py 的 xfade 链后
**同样命令有的跑 12s 完成、有的 98% CPU 空转 10 分钟不退出**——非确定性死锁，
且 timeout 杀 shell 会留孤儿 ffmpeg 继续吃 CPU，后续运行互相干扰，看起来像"图有毒"。

排查路径：`ffprobe -show_entries stream=r_frame_rate,avg_frame_rate,nb_frames` 两个帧率不一致即中招。
**修法：合成前把该段重包成 CFR**——
`ffmpeg -fflags +genpts -i v.mp4 -r 24 -c:v libx264 -crf 16 -preset fast -c:a copy v-fix.mp4`。
先 `pkill -f ffmpeg` 清孤儿再测，否则误判。

## 字幕窗口与 xfade 转场的账（2026-12-19《使至塞上》）

- `assemble.py` 的转场起点 = **LEN[i] − T**，比"段边界名义值"早 T/2。改任何一段时长（换视频、压尾帧），后面所有窗口都要跟着重对账，别只改一处。
- **末句字幕窗口必须收在尾帧转场开始之前**——否则竖排字和尾帧全文卡（横排整首）同框，等于双字幕。实测 s8 从 19.25 收到 18.15。
- 报题段字层窗口止于转场起点（t0@0:3.26），不是止于旁白句尾（3.34）。
- **一段 i2v 可以裁两半用**：vf4 前段（0–3.66，太阳还圆）做片头报题，后段（2.6–5.09，落日下沉+水光）做诗句段——省一整段 i2v 积分。裁切必须重编码（`-ss` + libx264），`-c copy` 会切在关键帧上不准。
- **preflight 真能抓到事**：用户习惯在画布顺手重点生成（f1 本地 20:27、节点 20:32），不跑对账就把旧图烘进成片。合成前必跑。


## node edit 成功≠改上了：文本替换落空会静默同步旧稿（2026-12-20《竹里馆》）

本地 `str.replace(old,new)` 的 old 串与文件实际文本差一个字（"那座"↔"的"）时**不报错、不改写**；
随后 `node edit --prompt "$(cat)"` 返回 ok=True，线上其实还是旧提示词。
两道防线：
1. 替换脚本必须 `assert old in s`（我写了 assert 的那次就抓到了，没写的那次就漏了）；
2. **node edit 之后必须 `node show` 回读**，比对关键句在不在、字数对不对——`edit ok` 只代表请求成功，不代表内容变了。

## HyperFrames 路线 B 的坑（2026-12-24《归园田居·其一》实测）

- **chrome-headless-shell 自动下载会卡死渲染**：`npx -y hyperframes render` 首次会从
  `storage.googleapis.com` 下固定版本（当时 CLI 0.10.68 钉 `158.0.8127.107`，105MB），
  国内实测只有 ~100KB/s → 25 分钟，期间终端只印 `Waiting for another hyperframes process…` / 超时。
  **修法**：从 npmmirror 手动下**同版本** zip（6.7 秒）：
  `curl -L -o chs.zip https://cdn.npmmirror.com/binaries/chrome-for-testing/158.0.8127.107/mac-arm64/chrome-headless-shell-mac-arm64.zip`
  → 解压 → `export HYPERFRAMES_BROWSER_PATH="…/chrome-headless-shell-mac-arm64/chrome-headless-shell"`。
  版本号看 `~/.npm/_npx/*/node_modules/hyperframes/dist/chunk-*.js` 里的 `CHROME_VERSION`
  （或跑 `hyperframes browser ensure --help` 的版本提示）；版本不对会被 `PINNED_SHELL_DIGESTS` 拒绝，
  走 `HYPERFRAMES_BROWSER_PATH` 可绕过 digest 校验。
- **超时被 kill 会留下悬挂渲染锁**：`~/.cache/hyperframes/.chrome-staging-*` / `.chrome.install.lock`、
  `.hyperframes/video-state-lock`。下次渲染会无限等「另一个 hyperframes 进程」。直接 `pkill -f hyperframes` 再删锁。
- **`npx hyperframes init` 会停在交互式提示不退出**（项目已生成）；脚本/CI 里加 `--non-interactive`。
- **`hyperframes check` 的三个常见报错**：
  `dead_stretch`（静止 >3s：给静止段加 `data-hold`）；
  `studio_missing_editable_id`（每个带 data-start 的 audio/img/video 都要 `id`）；
  `text_below_floor`（文字 <28px：纯图叠层无此问题，HTML 文字要注意）。
- **默认画质 crf16 → 46s 成片 200MB**（原 ffmpeg crf18 是 67MB）。交付用 `--crf 19`（126MB）或更高；
  注意 HyperFrames 渲染完**没有 loudnorm**，所以音频必须由 `assemble.py --audio-only` 出，
  别在 HTML 里摆 21 个 voice clip（那样响度 −9.9 LUFS，比目标 −16 响 6dB）。
- **别用 CDN 的 GSAP**：jsdelivr 在本机会 `curl: (35) Connection reset`。用 `templates/gsap.min.js`；
  `npx hyperframes render` 本身也需要 `npx -y`（首次装包要能访问 npm）。
- **校验要同数据源**：`assemble_args.txt` 与 `build_plan.json` 可能是**不同版本**（《归园田居·其一》里前者是实际成片的 46.3s 排期，
  `build_plan.json` 是一份未渲染的 52.5s 重排）；直接喂 `$(cat assemble_args.txt)` 才不会对错时间轴。
## ffmpeg 吃 stdin 造成「假死超时」（2026-12-23《归园田居·其一》）

不带 `-nostdin` 的 ffmpeg 在工具管道里会等键盘输入（'q' quit 交互），
表现为 60s/300s 超时但没有任何报错——**合成、混音、抽帧全中招**。
所有命令行 ffmpeg 一律 `-nostdin` ＋ `< /dev/null`；python 里 subprocess 传 `input=b''`。

## 环境声素材先量长度和尾部 fade（2026-12-23/24）

- `Crickets.mp3` 只有 9.4s（想要 18s）→ `-stream_loop N` 循环
- `Hard Rain.caf` 9.6s 且**尾部自带大 fade-out**（9.6s 处电平 −40）→ 循环也救不了，换 `Rain Heavy Thunder.caf`（34s 全程 −21~−26 平稳）
- 规矩：**任何环境声素材先 ffprobe 时长＋分段 volumedetect**，再决定循环/换源

## assemble.py 的 xfade 是累积重叠——帧长要加回 0.4×转场数（2026-12-23《其一》）

`off_i = off_{i-1} + LEN_{i-1} − T`，展开即 `off_i = ΣLEN(前) − T×i`。
排帧长时若按 `off=ΣLEN−T`（只减一次）算，每帧比计划漂晚 0.4×i 秒——
10 帧漂出 3.6s，句子漂出画面、字幕压到尾帧卡上。
**每段 LEN = 目标干净间隔 + T**；排期脚本必须 assert 实际 offs == 计划（plan.py 模板已含）。
