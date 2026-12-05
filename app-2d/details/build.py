"""Build the temple's seasonal detail plates and fixed-camera WebP loops."""
from concurrent.futures import ProcessPoolExecutor
from html import escape
from pathlib import Path

import numpy as np
from PIL import Image

from motion import FRAME_MS, FRAMES, draw_frame, prepare
from seasons import BUILDINGS, SEASONS, area_mask, embedded_art, panorama_variant, season_quadrant

HERE=Path(__file__).resolve().parent
REPO=HERE.parents[1]
SOURCE=REPO/"maps"/"temple-2d-autumn-ancient-trees.png"
OUTPUT=HERE/"media"

VIEWS=[
    ("bridge","豐干橋與石徑",288,746,248),
    ("creek","溪岸與竹林",505,767,283),
    ("gate","山門與石階",459,636,245),
    ("pavilion","橋邊亭與溪畔塔",133,597,252),
    ("gate-courts","山門兩側牆院",419,618,410),
    ("lotus","放生池鳥瞰",429,527,192),
    ("bell","池畔雙亭與鐘樓",411,468,301),
    ("main-court","大殿石階與殿前香爐",385,447,207),
    ("main-hall","大雄寶殿重檐",365,363,267),
    ("east-courts","東側院落與銀杏",568,367,230),
    ("west-courts","西側廊院與石階",124,311,228),
    ("upper-halls","後山殿群與古松",238,195,275),
    ("tower-court","後山塔院",487,183,189),
    ("upper-forest","後山古樹與步道",360,210,181),
]
CLOSE_VIEWS=[
    ("gate-front","山門近景","gate-seasons-reference.png",.53,.58),
    ("corridor","山門連廊","walk-east",.51,.62),
    ("waterside","放生池畔石徑","walk-water",.55,.62),
    ("pool-close","放生池水面與錦鯉","pool",.51,.53),
    ("bell-close","鐘亭與木槌","bell",.52,.54),
    ("hall-front","大殿前場近景","hall-seasons-reference.png",.53,.59),
    ("shrine","大殿內佛龕","hall",.50,.39),
    ("zen","禪堂百年菩提","zen",.52,.50),
    ("library","藏經閣內景","library",.55,.52),
    ("memorial","追思堂內景","memorial",.50,.55),
]
STILL_SIZE=(720,540)


def framing(image,x,y,width):
    height=width*.75
    left=min(max(0,x-width/2),image.width-width)
    top=min(max(0,y-height/2),image.height-height)
    return left,top,left+width,top+height


def export(job):
    season,slug,still,protect=job
    folder=OUTPUT/season
    still.save(folder/f"{slug}.jpg",quality=90,optimize=True)
    layers=prepare(still,slug,season,protect)
    frames=[draw_frame(layers,slug,season,tick) for tick in range(FRAMES)]
    frames[0].save(folder/f"{slug}.webp",save_all=True,append_images=frames[1:],
                   duration=FRAME_MS,loop=0,quality=77,method=1)
    print(f"{season}/{slug}",flush=True)


def jobs():
    old=(REPO/"offline"/"index.html").read_bytes()
    with Image.open(SOURCE) as original:
        panorama=original.convert("RGB")
    scale=panorama.width/688
    protection=Image.fromarray(np.uint8(area_mask(panorama.size,BUILDINGS,blur=2)*255))
    for season in SEASONS:
        folder=OUTPUT/season
        folder.mkdir(parents=True,exist_ok=True)
        view=panorama_variant(panorama,season)
        view.save(folder/"panorama.jpg",quality=89,optimize=True)
        for slug,_,x,y,width in VIEWS:
            box=framing(view,x*scale,y*scale,width*scale)
            still=view.resize(STILL_SIZE,Image.Resampling.LANCZOS,box=box)
            mask=protection.resize((448,336),Image.Resampling.BILINEAR,box=box)
            yield season,slug,still,np.asarray(mask,dtype=np.float32)/255
        for slug,_,source,x,y in CLOSE_VIEWS:
            if source.endswith(".png"):
                with Image.open(REPO/"maps"/source) as sheet:
                    art=season_quadrant(sheet.convert("RGB"),season)
            else:
                art=embedded_art(old,f"{source}-{season}")
            w,h=art.size
            box=framing(art,w*x,h*y,min(w,h/.75)*.98)
            yield season,slug,art.resize(STILL_SIZE,Image.Resampling.LANCZOS,box=box),None


def build_gallery():
    def cards(rows):
        for slug,name,*_ in rows:
            label=escape(name)
            path=f"media/autumn/{slug}"
            yield f"""      <article class="detail" data-scene="{slug}">
        <h2>{label}</h2>
        <img src="{path}.jpg" width="720" height="540" alt="{label}" loading="lazy">
        <div class="actions">
          <button type="button" aria-pressed="false" data-motion="{path}.webp">播放動態</button>
          <a href="{path}.jpg" data-download="jpg" download>靜態 JPG</a>
          <a href="{path}.webp" data-download="webp" download>動態 WebP</a>
        </div>
      </article>"""
    template=(HERE/"gallery.html").read_text(encoding="utf-8")
    template=template.replace("<!-- panorama scenes -->","\n".join(cards(VIEWS)))
    template=template.replace("<!-- interior scenes -->","\n".join(cards(CLOSE_VIEWS)))
    (HERE/"index.html").write_text(template,encoding="utf-8")


def main():
    with ProcessPoolExecutor(max_workers=4) as pool:
        list(pool.map(export,jobs()))
    build_gallery()


if __name__=="__main__":
    main()
