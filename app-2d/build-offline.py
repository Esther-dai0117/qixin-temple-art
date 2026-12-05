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
page = page.replace('<link rel="stylesheet" href="temple-2d.css">', f"<style>\n{css}</style>")


def embed_script(match):
    script = (APP / match["path"]).read_text(encoding="utf-8")
    return f"<script>\n{script}</script>"


script_tag = re.compile(r'<script src="(?P<path>[^"]+)" defer></script>\n')
scripts = [embed_script(match) for match in script_tag.finditer(page)]
page = script_tag.sub("", page)
page = page.replace("</body>", "\n".join(scripts) + "\n</body>")
(APP / "offline.html").write_text(page, encoding="utf-8")
