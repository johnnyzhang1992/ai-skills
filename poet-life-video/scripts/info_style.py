"""信息层样式的唯一来源。

封面卡片和正文卡片必须用同一套常量——之前两边各写各的（封面 0.72W/50 号/54 内边距，
正文 0.84W/34 号/34 内边距），结果同一支片子里两种卡片，看着像两个项目拼的。

改这里，`stamp_info.py` 和 `add_cover_credits.py` 一起生效。
"""

# ── 画布 ────────────────────────────────────────────────
CANVAS = (1080, 1920)
STAMP_H = 1890          # 正文图先归一到这个高度再排版，成片里 scale 到 1920

# ── 卡片（封面与正文共用）─────────────────────────────────
CARD_W_RATIO = 0.84     # 卡片宽 = 画面宽 × 0.84，固定
CARD_SIZE = 34          # 卡片字号，固定
CARD_LINE_GAP = 16      # 行距 = 字号 + 16
CARD_PAD = 34           # 左右内边距
CARD_PAD_V = 28         # 上下内边距
CARD_BOTTOM = 0.80      # 卡片下缘占比
# 视频号/抖音/小红书底部有标题＋账号＋进度条，约占 18–20%。
# 0.80 换算到 1920 高是 y=1536，卡片正好在安全线之上。
CARD_RADIUS = 8
CARD_FILL = (246, 241, 231, 224)
CARD_INK = (42, 31, 20)
CARD_NOTE = (96, 78, 58)
CARD_TURN = (150, 52, 38)
CARD_MAX_LINES = 6

# ── 角标 ────────────────────────────────────────────────
BADGE_SIZE = 38
BADGE_X = 46
BADGE_Y_RATIO = 0.038   # 0.020 时角标会压在树冠/飞叶等杂乱亮部上，读不清（杜甫 s2/s3 实测）；下移到 0.038
BADGE_BOX_H = 64

# ── 右上竖排名句 ────────────────────────────────────────
QUOTE_RIGHT = 140
QUOTE_TOP = 250
QUOTE_FLOOR = 1120
QUOTE_GAP = 24
QUOTE_SIZE = {5: 76, 7: 64, 10: 56}      # 按句式分档，不按屏变
QUOTE_INK = (252, 251, 247, 255)         # 统一白字
QUOTE_SHADOW = (0, 0, 0, 245)
QUOTE_BLUR = 11

# 楷体缺字（不报错，只画豆腐块）：✦ ✧ ▸ ▹ ・
# 可用：◆ ◇ — ※ ● ○ ★ → •
NOPULL = "「『（《"
PULL = "，。、；：！？」』）》…—"


def quote_size(longest):
    if longest <= 6:
        return 76
    if longest <= 8:
        return 64
    return 56


def card_geom(W, H, nlines, size=None):
    """卡片几何：下缘固定在 CARD_BOTTOM，高度随行数向上长。"""
    size = size or CARD_SIZE
    step = size + CARD_LINE_GAP
    cardw = int(W * CARD_W_RATIO)
    cardh = step * (nlines - 1) + size + 2 * CARD_PAD_V
    y1 = int(H * CARD_BOTTOM)
    return cardw, cardh, (W - cardw) // 2, y1 - cardh, y1, step
