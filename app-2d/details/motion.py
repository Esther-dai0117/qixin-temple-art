"""Choreographed, periodic layers for the temple illustrations."""
from math import cos, pi, sin
from random import Random
from zlib import crc32

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from seasons import amount, foliage_mask

FRAME_SIZE = (448,336)
FRAMES = 60
FRAME_MS = 84

# Areas of the close views are listed relative to a finished 4:3 frame.
# Panoramic terrain uses the foliage colors and individually drawn water masks.
LEAF_WINDOWS = {
    "gate-front": [(0,0,.38,.42),(.73,0,1,.26)],
    "hall-front": [(0,0,.58,.30),(.75,.28,1,.55)],
    "corridor": [(0,0,.56,.46),(0,.16,.27,.68)],
    "waterside": [(0,0,.49,.53),(0,.32,.22,.69)],
    "pool-close": [(0,0,.29,.32),(.65,0,1,.21)],
    "bell-close": [(0,0,.20,.37),(.86,.18,1,.66)],
    "zen": [(0,0,1,.39)],
}
WATER_WINDOWS = {
    "bridge": [( .06,.56),(.40,.48),(.48,.62),(.69,.75),(.86,.91),(1,1),(0,1)],
    "creek": [(0,.82),(.30,.78),(.56,.91),(.74,1),(0,1)],
    "lotus": [(.13,.29),(.72,.25),(.91,.50),(.72,.73),(.24,.63),(.09,.46)],
    "pool-close": [(.15,.35),(.47,.26),(.71,.29),(.92,.41),(.88,.63),
                   (.69,.78),(.51,.91),(.12,.94),(.07,.59)],
}
LIGHTS = {
    "shrine": ((.382,.626),(.655,.626)),
    "library": ((.65,.072),),
    "memorial": ((.264,.446),(.743,.446)),
    "main-hall": ((.51,.64),),
    "main-court": ((.52,.60),),
}

def soften(mask, edge):
    image=Image.fromarray(np.uint8(np.clip(mask,0,1)*255))
    return np.asarray(image.filter(ImageFilter.GaussianBlur(edge)),dtype=np.float32)/255


def prepare(still, scene, season, protection=None):
    image=still.resize(FRAME_SIZE,Image.Resampling.LANCZOS)
    pixels=np.asarray(image,dtype=np.float32)
    h,w=pixels.shape[:2]
    y,x=np.mgrid[:h,:w].astype(np.float32)
    pos_x,pos_y=x/w,y/h
    greenery=foliage_mask(pixels)
    if protection is None:
        selection=np.zeros_like(x)
        for l,t,r,b in LEAF_WINDOWS.get(scene,[]):
            selection=np.maximum(selection,(pos_x>l)&(pos_x<r)&(pos_y>t)&(pos_y<b))
        greenery*=selection
    else:
        greenery*=1-protection
    greenery=soften(greenery,1.3)
    water=np.zeros_like(x)
    if scene in WATER_WINDOWS:
        mask=Image.new("L",(w,h))
        ImageDraw.Draw(mask).polygon([(round(a*w),round(b*h)) for a,b in WATER_WINDOWS[scene]],fill=255)
        hsv=np.asarray(image.convert("HSV"),dtype=np.float32)
        hue,saturation,value=hsv.transpose(2,0,1)
        blue=amount(hue,61,81)*(1-amount(hue,150,169))
        if scene=="pool-close":
            blue=np.maximum(blue,amount(hue,37,62)*(1-amount(saturation,105,147)))
        water=soften(np.asarray(mask,dtype=np.float32)/255*blue*(1-amount(value,175,215)),1.7)
    phases=crc32(f"{scene}-{season}".encode())/2**32*2*pi
    rng=Random(f"{scene}-{season}")
    snow=[(rng.random(),rng.random(),rng.uniform(.65,1.5),rng.random())
          for _ in range(23)] if season=="winter" and scene not in ("shrine","library","memorial") else []
    return pixels,x,y,greenery,water,phases,snow


def draw_frame(layers, scene, season, index):
    rgb,x,y,greenery,water,offset,snow=layers
    h,w=rgb.shape[:2]
    a=index*2*pi/FRAMES
    wave=np.sin(a+x*.030+y*.020+offset)
    slow=np.sin(a*2-y*.16+x*.025+offset)
    # Tree limbs and river reflections move on separate masks. Roofs and masonry
    # are read from the original, at the same screen coordinate on every frame.
    dx=greenery*(1.45*wave+.52*np.sin(2*a+x*.077))+water*(2.00*slow+.56*wave)
    dy=greenery*.77*np.sin(a*2+y*.034+offset)+water*.66*np.cos(2*a+y*.21+offset)
    if scene=="bell-close":
        strike=((x-.615*w)/(.107*w))**2+((y-.618*h)/(.068*h))**2
        dx+=3.7*np.sin(a+offset)*np.clip(1-strike,0,1)**2
    if scene=="library":
        # Isolate the flowering branch and the pendant shade; shelves stay rigid.
        branch=((x-.735*w)/(.13*w))**2+((y-.451*h)/(.15*h))**2
        strand=np.clip(1-branch,0,1)**2
        lantern=np.clip(1-((x-.656*w)/(.05*w))**2-((y-.047*h)/(.095*h))**2,0,1)**2
        dx+=strand*2.2*wave+lantern*1.65*np.sin(a+offset)
        dy+=strand*.9*np.sin(a*2+x*.025)
    x2=np.clip(x+dx,0,w-1.001)
    y2=np.clip(y+dy,0,h-1.001)
    xi,yi=x2.astype(np.int32),y2.astype(np.int32)
    tx,ty=(x2-xi)[...,None],(y2-yi)[...,None]
    top=rgb[yi,xi]*(1-tx)+rgb[yi,xi+1]*tx
    bottom=rgb[yi+1,xi]*(1-tx)+rgb[yi+1,xi+1]*tx
    out=top*(1-ty)+bottom*ty
    out+=(water*(2.8*slow+.8*wave))[...,None]*np.array([1,.95,.85],dtype=np.float32)
    for index,(px,py) in enumerate(LIGHTS.get(scene,[])):
        width=.12*w if scene in ("main-hall","main-court") else .058*w
        halo=np.exp(-((x-px*w)/width)**2-((y-py*h)/(.09*h))**2)
        flicker=1.3*sin(a*3+index)+.7*cos(a*7+index*2)
        out+=(halo*flicker)[...,None]*np.array([3.7,2.4,1.14],dtype=np.float32)
    result=Image.fromarray(np.clip(out+.5,0,255).astype(np.uint8))
    paint=ImageDraw.Draw(result,"RGBA")
    for index,(px,py) in enumerate(LIGHTS.get(scene,[]) if scene in ("shrine","memorial") else []):
        height=h*(.012+.005*sin(4*a+index))
        cx=px*w+1.2*sin(5*a+index)
        props=[(cx-1.6,py*h),(cx+1.6,py*h),(cx+.8,py*h-height)]
        paint.polygon(props,fill=(255,209,110,80+round(44*(1+sin(3*a+index))/2)))
    for px,py,size,seed in snow:
        pos=(py+a/(2*pi))%1
        drift=(px+.045*sin(a+seed*2*pi))*w
        v=(pos*1.16-.08)*h
        alpha=round(40*sin(pi*pos)**2+42*seed*sin(pi*pos)**2)
        paint.ellipse((drift-size,v-size,drift+size,v+size),fill=(249,249,244,alpha))
    return result
