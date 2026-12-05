"""Create a standalone offline HTML file from the 2D sample."""
import base64
import mimetypes
import re
from pathlib import Path

APP = Path(__file__).resolve().parent


def embed_image(match):
    path = APP / match["path"]
    mime = mimetypes.guess_type(path)[0]
    if not mime or not mime.startswith("image/"):
        raise ValueError(f"Not an image: {path}")
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    return f'{match["prefix"]}data:{mime};base64,{data}"'


page = (APP / "index.html").read_text(encoding="utf-8")
page = re.sub(r'(?P<prefix><img\b[^>]*?\bsrc=")(?P<path>[^"]+)"', embed_image, page)
css = (APP / "temple-2d.css").read_text(encoding="utf-8")
script = (APP / "temple-2d.js").read_text(encoding="utf-8")
page = page.replace('<link rel="stylesheet" href="temple-2d.css">', f"<style>\n{css}</style>")
page = page.replace('<script src="temple-2d.js" defer></script>\n', "")
page = page.replace("</body>", f"<script>\n{script}</script>\n</body>")
(APP / "offline.html").write_text(page, encoding="utf-8")
