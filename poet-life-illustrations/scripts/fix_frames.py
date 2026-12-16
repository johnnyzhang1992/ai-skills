"""裁掉模式B拼版图里模型画出的装饰边框 / 白边，恢复为满幅插画。

两套判据：
1. 暗线框（原判据）：四周一圈深色装饰线，线外是浅色纸底。适合深色、浓墨画面。
2. 内容边界（新判据，2026-12-10 张炎册踩坑沉淀）：从有效格边缘往里找第一处「比纸底暗」的列/行。
   浅色画面（雪景、水田、白墙、淡彩）上暗线判据会失效，靠这一套兜住。
"""
from __future__ import annotations
import sys
from pathlib import Path
from PIL import Image

PAPER=(251,247,239)
# 切片图 826×563，真实内容格是左上角 768×512，右侧 58px、下侧 51px 是补边
VALID_W, VALID_H = 768, 512
SCAN = 70      # 四周最多往里找 70px
COL_T = 225    # 列均值低于此值视为「有内容」（白边实测 233–236，浅色墙面约 200）
ROW_T = 225    # 行均值低于此值视为「有内容」
LINE_T = 160   # 该列/行均值低于此值视为深色框线，需跳过线宽

def lum(rgb): return sum(rgb)/3
def dark_col(px,x,y0,y1,t=170): return sum(1 for y in range(y0,y1) if lum(px[x,y])<t)/(y1-y0)
def dark_row(px,y,x0,x1,t=170): return sum(1 for x in range(x0,x1) if lum(px[x,y])<t)/(x1-x0)
def light_col(px,x,y0,y1,t=210): return sum(1 for y in range(y0,y1) if lum(px[x,y])>t)/(y1-y0)
def light_row(px,y,x0,x1,t=210): return sum(1 for x in range(x0,x1) if lum(px[x,y])>t)/(x1-x0)

def _col_mean(px,x,y0,y1):
    return sum(lum(px[x,y]) for y in range(y0,y1))/(y1-y0)

def _row_mean(px,y,x0,x1):
    return sum(lum(px[x,y]) for x in range(x0,x1))/(x1-x0)

def find_frame_darkline(im):
    w,h=im.size; px=im.load()
    bw,bh=round(w*772/826), round(h*517/563)
    y0,y1=40,bh-40; x0,x1=40,bw-40
    L=0;R=bw;T=0;B=bh
    for x in range(3,35):
        if dark_col(px,x,y0,y1)>0.85 and light_col(px,x-3,y0,y1)>0.75:
            L=x+2; break
    for x in range(bw-4,bw-35,-1):
        if dark_col(px,x,y0,y1)>0.85 and light_col(px,x+3,y0,y1)>0.75:
            R=x-2; break
    for y in range(3,35):
        if dark_row(px,y,x0,x1)>0.85 and light_row(px,y-3,x0,x1)>0.75:
            T=y+2; break
    for y in range(bh-4,bh-35,-1):
        if dark_row(px,y,x0,x1)>0.85 and light_row(px,y+3,x0,x1)>0.75:
            B=y-2; break
    if (L>4 or T>4 or R<bw-4 or B<bh-4) and R-L>250 and B-T>200:
        return L,T,R,B,'darkline'
    return None

def _paper_ref(px, w, h):
    """用四个角的平均色当这张图的纸色基准。平台出图会整张偏暖，绝对色值靠不住。"""
    n=r=g=b=0
    for ox,oy in ((0,0),(w-12,0),(0,h-12),(w-12,h-12)):
        for y in range(oy,oy+12):
            for x in range(ox,ox+12):
                pr,pg,pb = px[x,y]; r+=pr; g+=pg; b+=pb; n+=1
    return (r/n, g/n, b/n)

def _is_paper_strip(px, x0, x1, y0, y1, ref):
    """条带是否基本上是均匀纸色（用与参考纸色的色距判定）。
    天空、水面、雪地都够亮，会骗过亮度阈值，但颜色离纸色远，这一关能挡住误裁。"""
    if x1 <= x0 or y1 <= y0: return True
    n = hit = 0
    for y in range(y0, y1, 3):
        for x in range(x0, x1, 3):
            pr,pg,pb = px[x,y]
            d = abs(pr-ref[0])+abs(pg-ref[1])+abs(pb-ref[2])
            n += 1
            hit += 1 if d < 60 else 0
    return n > 0 and hit/n > 0.85

def find_frame_content(im):
    """从有效格边缘往里找第一处「比纸底暗」的列/行，再确认外侧条带确实是纸色。
    若该列/行本身是深色装饰线（均值 < LINE_T），再跳过线宽，免得把框线留在画面里。"""
    LEFT_SKIP = 2
    w,h=im.size; px=im.load()
    bw=min(VALID_W,w); bh=min(VALID_H,h)
    ref=_paper_ref(px,w,h)
    y0,y1=30,max(60,bh-30); x0,x1=30,max(60,bw-30)
    L=0;R=bw;T=0;B=bh
    for x in range(0,min(SCAN,bw)):
        if _col_mean(px,x,y0,y1) < COL_T:
            c=x+(LEFT_SKIP if _col_mean(px,x,y0,y1) < LINE_T else 0)
            if _is_paper_strip(px,0,c,y0,y1,ref): L=c
            break
    for x in range(bw-1,max(-1,bw-SCAN),-1):
        if _col_mean(px,x,y0,y1) < COL_T:
            c=x+1-(LEFT_SKIP if _col_mean(px,x,y0,y1) < LINE_T else 0)
            if _is_paper_strip(px,c,bw,y0,y1,ref): R=c
            break
    for y in range(0,min(SCAN,bh)):
        if _row_mean(px,y,x0,x1) < ROW_T:
            c=y+(LEFT_SKIP if _row_mean(px,y,x0,x1) < LINE_T else 0)
            if _is_paper_strip(px,x0,x1,0,c,ref): T=c
            break
    for y in range(bh-1,max(-1,bh-SCAN),-1):
        if _row_mean(px,y,x0,x1) < ROW_T:
            c=y+1-(LEFT_SKIP if _row_mean(px,y,x0,x1) < LINE_T else 0)
            if _is_paper_strip(px,x0,x1,c,bh,ref): B=c
            break
    if (L>2 or T>2 or R<bw-2 or B<bh-2) and R-L>600 and B-T>400:
        return L,T,R,B,'content'
    return None

def find_frame(im):
    # 内容判据优先：暗线框情形下，它的「第一处变暗」正好落在框线上；
    # 暗线判据只在内容判据无法判定时兜底（它容易把窗棂、梁柱误认成框线）。
    return find_frame_content(im) or find_frame_darkline(im)

def fix(path, out=None):
    im=Image.open(path).convert('RGB'); w,h=im.size
    got=find_frame(im)
    if got is None:
        print(path.name,'无框'); return False
    L,T,R,B,mode=got
    inner=im.crop((L,T,R,B))
    bw,bh=round(w*772/826), round(h*517/563)
    inner=inner.resize((bw,bh), Image.LANCZOS)
    pad=Image.new('RGB',(w,h),PAPER); pad.paste(inner,(0,0))
    dst=out or path; pad.save(dst)
    print(path.name, f'裁框[{mode}] {L},{T},{R},{B}'); return True

if __name__=='__main__':
    for s in sys.argv[1:]: fix(Path(s))
