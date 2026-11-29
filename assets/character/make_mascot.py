"""Teal robot mascot pack generator (Pillow). Layers share one 800x800 canvas, so overlay each at (0,0)."""
from PIL import Image, ImageDraw
import os, sys
OUT = sys.argv[1] if len(sys.argv) > 1 else "mascot_1"
S = 2; W = H = 800
TEAL=(31,181,176); TEAL_D=(14,93,99); NAVY=(18,48,58); ORANGE=(255,146,43)
GLOW=(150,255,246); GRAY=(170,190,196); WHITE=(245,252,252)
def sc(v): return [int(x*S) for x in v] if isinstance(v,(list,tuple)) else int(v*S)
def canvas(): 
    im=Image.new("RGBA",(W*S,H*S),(0,0,0,0)); return im, ImageDraw.Draw(im)
def fin(im,name):
    im.resize((W,H),Image.LANCZOS).save(os.path.join(OUT,name))
def rr(d,box,r,fill=None,outline=None,w=0): d.rounded_rectangle(sc(box),radius=sc(r),fill=fill,outline=outline,width=sc(w))
def el(d,box,fill=None,outline=None,w=0): d.ellipse(sc(box),fill=fill,outline=outline,width=sc(w))
def ln(d,pts,fill,w): d.line([tuple(sc(p)) for p in pts],fill=fill,width=sc(w),joint="curve")

def body():
    im,d=canvas()
    # antenna
    ln(d,[(400,125),(400,70)],TEAL_D,10); el(d,(376,28,424,76),ORANGE,TEAL_D,6)
    # arms
    rr(d,(180,525,250,705),35,TEAL,TEAL_D,8); rr(d,(550,525,620,705),35,TEAL,TEAL_D,8)
    el(d,(184,690,246,752),GRAY,TEAL_D,8); el(d,(554,690,616,752),GRAY,TEAL_D,8)
    # neck + torso
    rr(d,(360,470,440,520),10,GRAY,TEAL_D,6)
    rr(d,(255,500,545,775),60,TEAL,TEAL_D,8)
    rr(d,(325,560,475,690),30,NAVY,TEAL_D,6)
    el(d,(372,590,428,646),ORANGE,None,0); el(d,(385,603,415,633),(255,200,120),None,0)
    # ears + head
    rr(d,(135,255,185,345),18,ORANGE,TEAL_D,7); rr(d,(615,255,665,345),18,ORANGE,TEAL_D,7)
    rr(d,(165,115,635,485),80,TEAL,TEAL_D,9)
    rr(d,(215,170,585,440),50,NAVY,TEAL_D,6)
    # shine
    ln(d,[(200,160),(260,135)],(255,255,255,120),10)
    fin(im,"body.png")

def eyes(kind,blink=False):
    im,d=canvas(); L,R,y=320,480,280
    def open_eye(cx,cy,rx,ry,px=0,py=0):
        el(d,(cx-rx,cy-ry,cx+rx,cy+ry),GLOW); el(d,(cx-rx*.45+px,cy-ry*.45+py,cx+rx*.45+px,cy+ry*.45+py),WHITE)
    def arc(cx,cy,r,up=True,w=12):
        box=(cx-r,cy-r*.8,cx+r,cy+r*.8)
        d.arc(sc(box),start=200 if up else 20,end=340 if up else 160,fill=GLOW,width=sc(w))
    if kind=="happy":
        arc(L,y+15,40); arc(R,y+15,40)
    elif blink:
        for cx in (L,R): ln(d,[(cx-38,y),(cx+38,y)],GLOW,12)
    elif kind=="neutral":
        open_eye(L,y,36,44); open_eye(R,y,36,44)
    elif kind=="surprised":
        open_eye(L,y,44,54); open_eye(R,y,44,54)
        ln(d,[(L-40,y-85),(L+40,y-95)],GLOW,8); ln(d,[(R-40,y-95),(R+40,y-85)],GLOW,8)
    elif kind=="thinking":
        open_eye(L,y,34,42,px=-10,py=-14); open_eye(R,y,34,42,px=-10,py=-14)
        ln(d,[(R-40,y-70),(R+40,y-90)],GLOW,8)
    elif kind=="sad":
        open_eye(L,y,34,40,py=8); open_eye(R,y,34,40,py=8)
        ln(d,[(L-40,y-72),(L+40,y-58)],GLOW,8); ln(d,[(R-40,y-58),(R+40,y-72)],GLOW,8)
    fin(im,f"eyes_{kind}_{'blink' if blink else 'open'}.png")

def mouth(v):
    im,d=canvas(); cx,cy=400,375
    if v=="A": ln(d,[(cx-45,cy),(cx+45,cy)],GLOW,12)
    elif v=="B": rr(d,(cx-52,cy-14,cx+52,cy+14),12,None,GLOW,8); ln(d,[(cx-40,cy),(cx+40,cy)],GLOW,4)
    elif v=="C": el(d,(cx-48,cy-26,cx+48,cy+26),NAVY,GLOW,9)
    elif v=="D": el(d,(cx-52,cy-42,cx+52,cy+42),(8,25,32),GLOW,9); el(d,(cx-28,cy+8,cx+28,cy+36),(255,120,120,200))
    elif v=="E": el(d,(cx-30,cy-30,cx+30,cy+30),(8,25,32),GLOW,9)
    elif v=="F": el(d,(cx-18,cy-18,cx+18,cy+18),(8,25,32),GLOW,9)
    elif v=="X": d.arc(sc((cx-50,cy-35,cx+50,cy+25)),start=20,end=160,fill=GLOW,width=sc(10))
    fin(im,f"mouth_{v}.png")

def compose(kind,v,blink=False):
    b=Image.open(f"{OUT}/body.png").copy()
    for n in (f"eyes_{kind}_{'blink' if blink else 'open'}.png",f"mouth_{v}.png"):
        b.alpha_composite(Image.open(f"{OUT}/{n}"))
    return b

if __name__=="__main__":
    os.makedirs(OUT,exist_ok=True); body()
    kinds=["neutral","happy","surprised","thinking","sad"]
    for k in kinds: eyes(k,False); eyes(k,True)
    vis="ABCDEFX"
    for v in vis: mouth(v)
    # ready-made composites (neutral+visemes, and each emotion at rest)
    os.makedirs(f"{OUT}/composed",exist_ok=True)
    for k in kinds:
        for v in vis: compose(k,v).save(f"{OUT}/composed/{k}_{v}.png")
        compose(k,"X",True).save(f"{OUT}/composed/{k}_blink.png")
    # preview sheet
    sheet=Image.new("RGBA",(len(vis)*260,2*260+260),(235,245,245,255))
    for i,v in enumerate(vis): sheet.alpha_composite(compose("neutral",v).resize((250,250)),(i*260,5))
    for i,k in enumerate(kinds): sheet.alpha_composite(compose(k,"C").resize((250,250)),(i*260,265))
    sheet.alpha_composite(compose("neutral","X",True).resize((250,250)),(5*260,265))
    sheet.save("preview_sheet.png")
