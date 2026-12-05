"""Render equal-scale viewpoints of the approved temple panorama."""
from html import escape
from math import cos, pi, sin
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parents[1] / "maps" / "temple-2d-autumn-ancient-trees.png"
OUTPUT = HERE / "media"
# Positions are measured on the same 688 × 860 overview used to frame the shots.
# Each row names the place, initial camera center, crop width and movement vector.
VIEWS = [
    ("bridge", "豐干橋與石徑", 288, 746, 248, 46, -27),
    ("creek", "溪岸與竹林", 505, 767, 283, 61, 5),
    ("gate", "山門與石階", 459, 636, 245, 2, -24),
    ("pavilion", "橋邊亭與溪畔塔", 133, 597, 252, -15, -10),
    ("gate-courts", "山門兩側牆院", 419, 618, 410, 48, 8),
    ("lotus", "放生池", 429, 527, 192, 7, -12),
    ("bell", "池畔雙亭與鐘樓", 411, 468, 301, 40, -7),
    ("main-court", "大殿石階與殿前香爐", 385, 447, 207, 2, -25),
    ("main-hall", "大雄寶殿重檐", 365, 363, 267, 8, -12),
    ("east-courts", "東側院落與銀杏", 568, 367, 230, 36, -10),
    ("west-courts", "西側廊院與石階", 124, 311, 228, 9, -25),
    ("upper-halls", "後山殿群與古松", 238, 195, 275, -25, -15),
    ("tower-court", "後山塔院", 487, 183, 189, -2, -8),
    ("upper-forest", "後山古樹與步道", 360, 210, 181, 18, -14),
]
INTERIORS = [
    ("shrine", "大殿內佛龕", "hall.jpg", .50, .39, -.005, -.025),
    ("zen", "禪堂百年菩提", "zen.jpg", .52, .59, -.025, -.01),
    ("library", "藏經閣內景", "library.jpg", .50, .54, .027, -.005),
    ("memorial", "追思堂內景", "memorial.jpg", .50, .54, -.022, -.015),
]
WATER = {
    "bridge": [(252,756,11),(281,769,13),(303,780,10)],
    "creek": [(410,801,12),(451,819,13),(499,838,13)],
    "lotus": [(404,526,12),(436,518,12),(456,529,9)],
}


def framing(image, center_x, center_y, width_px):
    height_px = width_px * .75
    left = min(max(0, center_x - width_px / 2), image.width - width_px)
    top = min(max(0, center_y - height_px / 2), image.height - height_px)
    return left, top, left + width_px, top + height_px


def render(image, x, y, width, size):
    crop = framing(image,x,y,width)
    return image.resize(size, Image.Resampling.LANCZOS, box=crop)


def draw_ripples(frame, crop, ripples, scale, phase):
    overlay = ImageDraw.Draw(frame, "RGBA")
    left, top, right, bottom = crop
    for index, (x, y, length) in enumerate(ripples):
        for band in range(3):
            beat = phase+index*1.6+band*.6
            x_px = (x*scale-left)*frame.width/(right-left)+sin(beat)*2
            y_px = ((y+band*3)*scale-top)*frame.height/(bottom-top)
            span = length*scale*frame.width/(right-left)
            points = [(x_px + u*span/8, y_px + sin(u*.38+beat)*.8)
                      for u in range(-8,9)]
            overlay.line(points, fill=(232,237,213,round(13+25*(1+sin(beat))*.5)))


def export_view(image, slug, x, y, width, dx, dy, water_scale=0):
    still = render(image,x,y,width,(720,540))
    still.save(OUTPUT / f"{slug}.jpg",quality=91,optimize=True)
    frames = []
    for index in range(48):
        phase = index*2*pi/48
        ease = (1-cos(phase))/2
        crop = framing(image,x+dx*ease,y+dy*ease,width*(1-.17*ease))
        frame = image.resize((448,336),Image.Resampling.LANCZOS,box=crop)
        if slug in WATER:
            draw_ripples(frame,crop,WATER[slug],water_scale,phase)
        frames.append(frame)
    frames[0].save(OUTPUT / f"{slug}.webp",save_all=True,append_images=frames[1:],
                   duration=84,loop=0,quality=78,method=3,minimize_size=True)


def build_gallery():
    def card(slug,name):
        label = escape(name)
        return f"""      <article class="detail">
        <h2>{label}</h2>
        <img src="media/{slug}.jpg" width="720" height="540" alt="{label}" loading="lazy">
        <div class="actions">
          <button type="button" aria-pressed="false" data-motion="media/{slug}.webp">播放動態</button>
          <a href="media/{slug}.jpg" download>靜態 JPG</a>
          <a href="media/{slug}.webp" download>動態 WebP</a>
        </div>
      </article>"""
    template = (HERE / "gallery.html").read_text(encoding="utf-8")
    template = template.replace("<!-- panorama scenes -->", "\n".join(card(*row[:2]) for row in VIEWS))
    template = template.replace("<!-- interior scenes -->", "\n".join(card(*row[:2]) for row in INTERIORS))
    (HERE / "index.html").write_text(template,encoding="utf-8")


def main():
    OUTPUT.mkdir(exist_ok=True)
    with Image.open(SOURCE) as panorama:
        image = panorama.convert("RGB")
        scale = image.width/688
        for slug, _, x, y, width, dx, dy in VIEWS:
            export_view(image,slug,x*scale,y*scale,width*scale,dx*scale,dy*scale,scale)
    for slug, _, filename, x, y, dx, dy in INTERIORS:
        with Image.open(HERE.parent / "art" / filename) as art:
            image = art.convert("RGB")
            width,height = image.size
            export_view(image,slug,x*width,y*height,min(width,height/.75)*.94,dx*width,dy*height)
    build_gallery()


if __name__ == "__main__":
    main()
