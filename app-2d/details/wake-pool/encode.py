"""Encode the lemo-wake pool frames for preview or the four-season gallery."""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image

parser=argparse.ArgumentParser()
parser.add_argument("frames",type=Path)
parser.add_argument("output",type=Path)
parser.add_argument("--gallery",action="store_true",help="Use the 4:3 close-view framing")
args=parser.parse_args()
frames=[]
for path in sorted(args.frames.glob("f_*.png")):
    with Image.open(path) as source:
        image=source.convert("RGB")
        if args.gallery:
            width,height=image.size
            crop_width=min(width,height/.75)*.98
            left=min(max(0,width*.51-crop_width/2),width-crop_width)
            top=min(max(0,height*.53-crop_width*.375),height-crop_width*.75)
            crop=(left,top,left+crop_width,top+crop_width*.75)
            image=image.resize((448,336),Image.Resampling.LANCZOS,box=crop)
        frames.append(image)
if len(frames)!=90:
    raise ValueError(f"Expected 90 PNG frames from the 5-second lemo-wake project, got {len(frames)}")
thumbs=np.stack([np.asarray(im)[::4,::4] for im in frames]).astype(np.int16)
seam=np.abs(thumbs[-1]-thumbs[0]).mean()
steps=np.abs(np.diff(thumbs,axis=0)).mean(axis=(1,2,3))
if seam > max(3,np.percentile(steps,95)*1.25):
    raise ValueError(f"Loop seam is visible: {seam:.2f}")
frames[0].save(args.output,save_all=True,append_images=frames[1:],loop=0,
               duration=56,quality=84,method=1)
with Image.open(args.output) as encoded:
    assert encoded.n_frames==90 and encoded.info["loop"]==0
print(f"{args.output}, {len(frames)} frames, loop seam {seam:.2f}")
