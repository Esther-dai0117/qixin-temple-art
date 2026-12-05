from pathlib import Path
import argparse
from math import hypot
import numpy as np
from PIL import Image,ImageDraw,ImageFilter

options=argparse.ArgumentParser()
options.add_argument('src',type=Path,help='The src directory from lemo-wake new_project.py')
args=options.parse_args()
root=args.src/'assets'
with Image.open(root/'source.jpg') as source:
    image=source.convert('RGB')
if image.size != (766,510):
    raise ValueError("The koi masks are measured on the 766×510 autumn pond illustration.")
original=np.asarray(image,dtype=np.float32)
shapes=[
 [(240,258),(252,251),(265,244),(283,239),(298,238),(304,240),(301,243),(288,245),(280,251),(274,250),(261,252),(249,257)],
 [(301,321),(311,327),(327,330),(344,339),(353,346),(360,355),(359,357),(349,353),(339,348),(333,350),(328,344),(315,338)],
 [(340,369),(346,366),(358,362),(366,358),(372,357),(372,360),(395,360),(411,354),(420,348),(416,354),(408,357),(414,363),(400,361),(388,363),(379,365),(376,369),(367,368),(360,367),(354,372),(342,374)]
]
axes=[
    ((244,256),(300,240)),
    ((308,329),(349,348)),
    ((412,355),(343,370)),
]
fish_mask=Image.new('L',image.size)
for outline in shapes:
    ImageDraw.Draw(fish_mask).polygon(outline,fill=255)
fish_pixels=np.asarray(fish_mask.filter(ImageFilter.MaxFilter(13)))>0
plate=original.copy()
for index,polygon in enumerate(shapes):
    mask=Image.new('L',image.size)
    ImageDraw.Draw(mask).polygon(polygon,fill=255)
    cut=mask.filter(ImageFilter.GaussianBlur(.75))
    erase=mask.filter(ImageFilter.MaxFilter(15)).filter(ImageFilter.GaussianBlur(2.5))
    rgba=image.copy()
    rgba.putalpha(cut)
    # Align the painted spine so the canvas can flex the tail independently.
    (tail_x,tail_y),(head_x,head_y)=axes[index]
    length=hypot(head_x-tail_x,head_y-tail_y)
    ux,uy=(head_x-tail_x)/length,(head_y-tail_y)/length
    width,height=round(length)+19,34
    x,y=(tail_x+head_x)/2,(tail_y+head_y)/2
    coefficients=(ux,-uy,x-ux*width/2+uy*height/2,
                  uy,ux,y-uy*width/2-ux*height/2)
    aligned=rgba.transform((width,height),Image.Transform.AFFINE,coefficients,
                           resample=Image.Resampling.BICUBIC)
    aligned.save(root/f'fish-{index}.png')
    x0,y0,x1,y1=erase.getbbox()
    opacity=np.asarray(erase,dtype=np.float32)[y0:y1,x0:x1,None]/255
    target=original[y0:y1,x0:x1]
    margin=(opacity[...,0]>.035)&(opacity[...,0]<.30)&~fish_pixels[y0:y1,x0:x1]
    painted=opacity[...,0]>.04
    best=None
    # Match the ring around the fish to nearby water. Exclude donor patches
    # containing any of the three originals, including their outer fins.
    for dy in (-48,-39,-32,-25,27,34,42,51):
        for dx in (-30,-19,-8,0,9,20,30):
            donor=original[y0+dy:y1+dy,x0+dx:x1+dx]
            blocked=fish_pixels[y0+dy:y1+dy,x0+dx:x1+dx]
            if np.any(blocked&painted):
                continue
            correction=(target[margin]-donor[margin]).mean(axis=0)
            cost=np.abs(target[margin]-donor[margin]-correction).mean()+.028*hypot(dx,dy)
            if best is None or cost<best[0]:
                best=cost,donor+np.clip(correction,-16,16)
    if best is None:
        raise ValueError(f"Could not find a clear water patch for koi {index+1}.")
    region=plate[y0:y1,x0:x1]
    region[:]=region*(1-opacity)+best[1]*opacity
Image.fromarray(np.clip(plate+.5,0,255).astype('uint8')).save(root/'plate.png')
(args.src/'index.html').write_text(Path(__file__).with_name('scene.html').read_text(encoding='utf-8'),encoding='utf-8')
