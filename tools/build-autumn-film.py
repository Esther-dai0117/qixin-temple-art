"""Bundle the autumn vignette into a self-contained, offline HTML file."""
import base64
import mimetypes
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app"
html = (APP / "autumn-film.html").read_text()
script = (APP / "autumn-film.js").read_text()
for name in (
    "assets/autumn-film/gate.jpg",
    "assets/autumn-film/hall.jpg",
    "../maps/censer-reference.jpg",
    "../characters/laypeople/ritual-woman-hall.png",
):
    data = base64.b64encode((APP / name).read_bytes()).decode("ascii")
    url = f"data:{mimetypes.guess_type(name)[0]};base64,{data}"
    html = html.replace(name, url)
    script = script.replace(name, url)
html = html.replace('<script src="autumn-film.js"></script>', f"<script>{script}</script>")
(ROOT / "offline" / "autumn-film.html").write_text(html)
