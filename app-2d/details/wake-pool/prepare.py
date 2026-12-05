from pathlib import Path
import argparse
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
fish_info=[]
plate=original.copy()
for index,polygon in enumerate(shapes):
    mask=Image.new('L',image.size)
    ImageDraw.Draw(mask).polygon(polygon,fill=255)
    cut=mask.filter(ImageFilter.GaussianBlur(.75))
    erase=mask.filter(ImageFilter.MaxFilter(11)).filter(ImageFilter.GaussianBlur(2.3))
    rgba=image.copy()
    rgba.putalpha(cut)
    bbox=cut.getbbox()
    rgba.crop(bbox).save(root/f'fish-{index}.png')
    x,y,r,b=bbox
    fish_info.append(((x+r)/2,(y+b)/2))
    opacity=np.asarray(erase,dtype=np.float32)[...,None]/255
    offset=[(-4,14),(8,-17),(-7,16)][index]
    # Replace the original fish footprint with neighbouring water texture.
    patch=np.roll(original,offset,axis=(1,0))
    plate=plate*(1-opacity)+patch*opacity
Image.fromarray(np.clip(plate+.5,0,255).astype('uint8')).save(root/'plate.png')
(args.src/'index.html').write_text(Path(__file__).with_name('scene.html').read_text(encoding='utf-8'),encoding='utf-8')
print(fish_info)
