"""裁掉模式B拼版图里模型画出的装饰边框，恢复为满幅插画。"""
from __future__ import annotations
import sys
from pathlib import Path
from PIL import Image

PAPER=(251,247,239)
def lum(rgb): return sum(rgb)/3
def dark_col(px,x,y0,y1,t=170): return sum(1 for y in range(y0,y1) if lum(px[x,y])<t)/(y1-y0)
def dark_row(px,y,x0,x1,t=170): return sum(1 for x in range(x0,x1) if lum(px[x,y])<t)/(x1-x0)
def light_col(px,x,y0,y1,t=210): return sum(1 for y in range(y0,y1) if lum(px[x,y])>t)/(y1-y0)
def light_row(px,y,x0,x1,t=210): return sum(1 for x in range(x0,x1) if lum(px[x,y])>t)/(x1-x0)

def find_frame(im):
    w,h=im.size; px=im.load()
    bw,bh=round(w*772/826), round(h*517/563)  # 补边前有效格
    y0,y1=40,bh-40; x0,x1=40,bw-40
    L=0;R=bw;T=0;B=bh
    # 左：暗线列且其左侧2-3列为浅色
    for x in range(3,35):
        if dark_col(px,x,y0,y1)>0.85 and light_col(px,x-3,y0,y1)>0.75:
            L=x+2; break
    # 右：暗线列且其右侧2-3列为浅色（补边区）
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
        return L,T,R,B
    return None

def fix(path, out=None):
    im=Image.open(path).convert('RGB'); w,h=im.size
    box=find_frame(im)
    if box is None:
        print(path.name,'无框'); return False
    L,T,R,B=box
    inner=im.crop((L,T,R,B))
    bw,bh=round(w*772/826), round(h*517/563)
    inner=inner.resize((bw,bh), Image.LANCZOS)
    pad=Image.new('RGB',(w,h),PAPER); pad.paste(inner,(0,0))
    dst=out or path; pad.save(dst)
    print(path.name, f'裁框 {box}'); return True

if __name__=='__main__':
    for s in sys.argv[1:]: fix(Path(s))
