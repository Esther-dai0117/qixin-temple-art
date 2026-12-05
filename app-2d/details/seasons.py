"""Four-season sources for the 2D details gallery."""
import base64
from io import BytesIO
import re

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SEASONS = {"spring": "春", "summer": "夏", "autumn": "秋", "winter": "冬"}

# Protected architecture and surfaces measured on the approved 688×860 view.
BUILDINGS = [
    (108,93,232,149), (179,155,284,214), (236,229,354,285),
    (40,207,140,253), (40,265,155,357), (124,367,203,403),
    (251,293,469,408), (348,409,423,473),
    (284,433,347,519), (476,420,553,499), (403,554,541,650),
    (421,649,506,719), (32,520,111,694), (122,598,195,675),
    (207,718,376,785), (448,131,514,217), (469,216,565,302),
    (508,316,682,414), (551,398,654,460), (209,598,439,684),
    (339,478,501,556),
]
SNOW_ROOFS = [
    [(115,100),(204,95),(226,114),(113,121)],
    [(195,165),(262,163),(281,184),(189,190)],
    [(245,229),(329,230),(351,248),(240,254)],
    [(257,321),(304,300),(403,299),(467,331),(416,348),(256,345)],
    [(252,346),(456,344),(469,359),(427,369),(262,369)],
    [(402,569),(489,564),(530,593),(525,605),(399,612),(387,599)],
    [(42,212),(108,207),(134,230),(41,235)],
    [(49,273),(124,269),(135,286),(45,292)],
    [(59,309),(141,307),(165,326),(56,333)],
    [(450,143),(479,128),(510,146),(478,157)],
    [(472,217),(511,211),(535,235),(465,236)],
    [(480,261),(545,254),(566,275),(479,280)],
    [(492,432),(514,423),(542,439),(495,450)],
    [(286,457),(308,433),(338,450),(288,472)],
    [(320,403),(435,402),(463,416),(434,425),(322,422)],
    [(343,411),(386,413),(423,467),(383,469)],
    [(428,652),(474,649),(513,704),(471,713)],
    [(217,733),(261,707),(301,721),(354,773),(323,781),(285,741),(248,729)],
    [(534,321),(584,318),(602,335),(541,348)],
    [(583,407),(633,411),(655,444),(611,449)],
]


def amount(values, low, high):
    t = np.clip((values-low)/(high-low),0,1)
    return t*t*(3-2*t)


def area_mask(size, boxes=(), polygons=(), blur=2):
    image = Image.new("L",size)
    pen = ImageDraw.Draw(image)
    scale = image.width/688
    for coords in boxes:
        pen.rectangle([round(x*scale) for x in coords],fill=255)
    for shape in polygons:
        pen.polygon([(round(x*scale),round(y*scale)) for x,y in shape],fill=255)
    return np.asarray(image.filter(ImageFilter.GaussianBlur(blur)),dtype=np.float32)/255


def foliage_mask(pixels):
    image = Image.fromarray(pixels.astype(np.uint8))
    hue,saturation,value = np.asarray(image.convert("HSV"),dtype=np.float32).transpose(2,0,1)
    amber = (1-amount(hue,34,44))*amount(saturation,63,106)*amount(value,87,118)
    green = amount(hue,42,56)*(1-amount(hue,103,119))*amount(saturation,36,70)*amount(value,44,72)
    return np.clip(amber+green,0,1)


def panorama_variant(panorama, season):
    if season == "autumn":
        return panorama.copy()
    pixels = np.asarray(panorama,dtype=np.float32)
    hue,saturation,value = np.asarray(panorama.convert("HSV"),dtype=np.float32).transpose(2,0,1)
    protect = area_mask(panorama.size, BUILDINGS, blur=4)
    ys,xs = np.mgrid[:panorama.height,:panorama.width].astype(np.float32)
    xs *= 688/panorama.width
    ys *= 860/panorama.height
    tree_canopies = [(566,373,44,28),(312,570,32,48),(191,450,49,30),(603,481,36,31)]
    for x,y,rx,ry in tree_canopies:
        canopy = np.exp(-2*((xs-x)/rx)**2-2*((ys-y)/ry)**2)
        protect *= 1-.95*canopy
    foliage = foliage_mask(pixels)*(1-protect)
    warm_leaves = foliage*(1-amount(hue,43,53))
    if season in ("spring","summer"):
        if season == "summer":
            target_hue = 58+np.clip((hue-25)*.25,-6,15)
            hue += (target_hue-hue)*warm_leaves*.92
            saturation += 11*foliage
            value *= 1-.12*foliage
        else:
            target_hue = 51+np.clip((hue-26)*.22,-5,14)
            hue += (target_hue-hue)*warm_leaves*.88
            saturation *= 1-.30*foliage
            value += 9*foliage
        hsv = np.stack((hue,saturation,value),axis=-1)
        result = np.asarray(Image.fromarray(np.clip(hsv,0,255).astype(np.uint8),"HSV").convert("RGB"),dtype=np.float32)
        # Keep flowering crowns at fixed locations in the approved composition.
        if season == "spring":
            clusters = [(175,441,42,33),(554,369,41,25),(289,191,26,17),
                        (108,569,57,31),(605,479,46,34),(67,777,49,26)]
            blossoms = np.zeros_like(foliage)
            for x,y,rx,ry in clusters:
                crown = np.exp(-2*((xs-x)/rx)**2-2*((ys-y)/ry)**2)
                blossoms = np.maximum(blossoms,crown)
            tint = blossoms*foliage*amount(value,120,168)*(.67+.18*np.sin(xs*.73+ys*.89))
            petal = np.clip(result.mean(axis=2)[...,None]+[68,12,29],0,255)
            result += (petal-result)*tint[...,None]
    else:
        roof_snow = area_mask(panorama.size,polygons=SNOW_ROOFS,blur=1.35)
        frost = foliage*amount(value,87,188)*.63
        coat = np.maximum(frost,roof_snow*.82)
        brightness = pixels @ [.299,.587,.114]
        near_white = np.clip(202+brightness*.19,0,255)[...,None]+[0,3,6]
        muted = brightness[...,None]+[-4,3,10]
        result = pixels+(muted-pixels)*(0.17+.58*foliage[...,None])
        result += (near_white-result)*coat[...,None]
    return Image.fromarray(np.clip(result,0,255).astype(np.uint8))


def embedded_art(html, name):
    match = re.search(rb'data-art="'+name.encode()+rb'">data:image/jpeg;base64,([^<]+)</script>', html)
    if not match:
        raise ValueError(f"Missing seasonal artwork: {name}")
    with Image.open(BytesIO(base64.b64decode(match[1],validate=True))) as source:
        return source.convert("RGB")


def season_quadrant(source, season):
    column,row = {"spring": (0,0), "summer": (1,0), "autumn": (0,1), "winter": (1,1)}[season]
    return source.crop((column*source.width//2,row*source.height//2,
                        (column+1)*source.width//2,(row+1)*source.height//2))
