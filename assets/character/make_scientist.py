"""Cartoon scientist mascot pack (Pillow). Same layer names/canvas as the robot pack: 800x800, overlay at (0,0)."""
from PIL import Image, ImageDraw
import os, sys
OUT = sys.argv[1] if len(sys.argv) > 1 else "scientist_1"
S=2; W=H=800
SKIN=(255,214,178); SKIN_D=(214,160,120); OL=(70,45,40); HAIR=(120,80,60); HAIR_L=(150,105,80)
COAT=(250,252,252); COAT_S=(205,222,226); SHIRT=(31,181,176); FRAME=(30,70,90); LENS=(210,240,250,120)
PEN=(255,146,43); WHITE=(255,255,255); BLUSH=(255,160,150,150)
def sc(v): return [int(x*S) for x in v] if isinstance(v,(list,tuple)) else int(v*S)
def canvas():
    im=Image.new("RGBA",(W*S,H*S),(0,0,0,0)); return im,ImageDraw.Draw(im)
def fin(im,n): im.resize((W,H),Image.LANCZOS).save(os.path.join(OUT,n))
def rr(d,b,r,f=None,o=None,w=0): d.rounded_rectangle(sc(b),radius=sc(r),fill=f,outline=o,width=sc(w))
def el(d,b,f=None,o=None,w=0): d.ellipse(sc(b),fill=f,outline=o,width=sc(w))
def ln(d,p,f,w): d.line([tuple(sc(x)) for x in p],fill=f,width=sc(w),joint="curve")
def poly(d,p,f,o=None,w=0):
    d.polygon([tuple(sc(x)) for x in p],fill=f)
    if o: d.line([tuple(sc(x)) for x in p+[p[0]]],fill=o,width=sc(w),joint="curve")

def body():
    im,d=canvas()
    # back hair (wild tufts)
    for cx,cy,r in [(250,170,70),(330,115,75),(420,100,80),(510,120,75),(570,180,68),(210,260,55),(590,265,55)]:
        el(d,(cx-r,cy-r,cx+r,cy+r),HAIR,OL,7)
    # arms (sleeves) + hands
    rr(d,(165,545,245,735),38,COAT,OL,8); rr(d,(555,545,635,735),38,COAT,OL,8)
    el(d,(170,715,240,785),SKIN,OL,8); el(d,(560,715,630,785),SKIN,OL,8)
    # neck + coat + shirt
    rr(d,(365,455,435,545),12,SKIN,OL,7)
    rr(d,(225,515,575,800),70,COAT,OL,8)
    poly(d,[(345,520),(455,520),(400,640)],SHIRT,OL,6)
    poly(d,[(330,515),(400,640),(335,600)],COAT,OL,6); poly(d,[(470,515),(400,640),(465,600)],COAT,OL,6)
    ln(d,[(400,650),(400,790)],COAT_S,6)
    # pocket + pen
    rr(d,(445,660,540,735),10,COAT,OL,6); rr(d,(498,628,512,670),5,PEN,OL,4); rr(d,(472,640,486,672),5,SHIRT,OL,4)
    # ears + head
    el(d,(170,300,235,400),SKIN,OL,7); el(d,(565,300,630,400),SKIN,OL,7)
    el(d,(195,125,605,500),SKIN,OL,9)
    # front hair swoosh
    poly(d,[(205,290),(230,190),(330,135),(450,125),(560,160),(595,290),(540,220),(450,190),(340,205),(260,235)],HAIR,OL,8)
    ln(d,[(300,160),(380,140)],HAIR_L,10); ln(d,[(440,140),(520,160)],HAIR_L,10)
    # blush + nose
    el(d,(235,360,295,400),BLUSH); el(d,(505,360,565,400),BLUSH)
    d.arc(sc((380,345,425,385)),start=20,end=160,fill=SKIN_D,width=sc(7))
    # glasses
    for cx in (320,480): el(d,(cx-62,238,cx+62,362),LENS,FRAME,9)
    ln(d,[(382,300),(418,300)],FRAME,9); ln(d,[(258,295),(205,285)],FRAME,8); ln(d,[(542,295),(595,285)],FRAME,8)
    fin(im,"body.png")

def eyes(k,blink=False):
    im,d=canvas(); L,R,y=320,480,300
    def eye(cx,rx=30,ry=36,px=0,py=0):
        el(d,(cx-rx,y-ry,cx+rx,y+ry),WHITE,OL,5); el(d,(cx-rx*.5+px,y-ry*.5+py,cx+rx*.5+px,y+ry*.5+py),OL)
        el(d,(cx-rx*.2+px+4,y-ry*.35+py,cx+rx*.05+px+4,y-ry*.1+py),WHITE)
    def brow(x1,y1,x2,y2): ln(d,[(x1,y1),(x2,y2)],OL,10)
    def arc(cx,up=True):
        d.arc(sc((cx-32,y-22,cx+32,y+30)),start=200 if up else 20,end=340 if up else 160,fill=OL,width=sc(10))
    if k=="happy":
        arc(L); arc(R); brow(L-35,y-80,L+35,y-88); brow(R-35,y-88,R+35,y-80)
    elif blink:
        for cx in (L,R): arc(cx,False)
        brow(L-35,y-76,L+35,y-80); brow(R-35,y-80,R+35,y-76)
    elif k=="neutral":
        eye(L); eye(R); brow(L-35,y-76,L+35,y-80); brow(R-35,y-80,R+35,y-76)
    elif k=="surprised":
        eye(L,36,44); eye(R,36,44); brow(L-38,y-90,L+38,y-100); brow(R-38,y-100,R+38,y-90)
    elif k=="thinking":
        eye(L,px=-9,py=-10); eye(R,px=-9,py=-10); brow(L-35,y-74,L+35,y-72); brow(R-35,y-98,R+35,y-82)
    elif k=="sad":
        eye(L,py=6); eye(R,py=6); brow(L-35,y-70,L+35,y-84); brow(R-35,y-84,R+35,y-70)
    fin(im,f"eyes_{k}_{'blink' if blink else 'open'}.png")

def mouth(v):
    im,d=canvas(); cx,cy=400,432; DK=(110,40,45)
    if v=="A": ln(d,[(cx-34,cy),(cx+34,cy)],OL,9)
    elif v=="B": rr(d,(cx-40,cy-12,cx+40,cy+14),10,WHITE,OL,6); ln(d,[(cx-38,cy),(cx+38,cy)],OL,3)
    elif v=="C": el(d,(cx-38,cy-20,cx+38,cy+22),DK,OL,6)
    elif v=="D": el(d,(cx-44,cy-28,cx+44,cy+38),DK,OL,6); el(d,(cx-24,cy+10,cx+24,cy+34),(240,110,120)); rr(d,(cx-30,cy-24,cx+30,cy-8),6,WHITE)
    elif v=="E": el(d,(cx-24,cy-26,cx+24,cy+26),DK,OL,6)
    elif v=="F": el(d,(cx-15,cy-15,cx+15,cy+15),DK,OL,6)
    elif v=="X": d.arc(sc((cx-40,cy-30,cx+40,cy+22)),start=20,end=160,fill=OL,width=sc(8))
    fin(im,f"mouth_{v}.png")

def compose(k,v,blink=False):
    b=Image.open(f"{OUT}/body.png").copy()
    for n in (f"eyes_{k}_{'blink' if blink else 'open'}.png",f"mouth_{v}.png"): b.alpha_composite(Image.open(f"{OUT}/{n}"))
    return b

if __name__=="__main__":
    os.makedirs(OUT,exist_ok=True); body()
    kinds=["neutral","happy","surprised","thinking","sad"]; vis="ABCDEFX"
    for k in kinds: eyes(k,False); eyes(k,True)
    for v in vis: mouth(v)
    os.makedirs(f"{OUT}/composed",exist_ok=True)
    for k in kinds:
        for v in vis: compose(k,v).save(f"{OUT}/composed/{k}_{v}.png")
        compose(k,"X",True).save(f"{OUT}/composed/{k}_blink.png")
    sheet=Image.new("RGBA",(len(vis)*260,2*260),(235,245,245,255))
    for i,v in enumerate(vis): sheet.alpha_composite(compose("neutral",v).resize((250,250)),(i*260,5))
    for i,k in enumerate(kinds): sheet.alpha_composite(compose(k,"C").resize((250,250)),(i*260,265))
    sheet.alpha_composite(compose("neutral","X",True).resize((250,250)),(5*260,265))
    sheet.save("preview_scientist.png")
