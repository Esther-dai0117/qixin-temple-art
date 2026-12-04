"""Bundle the autumn vignette into a self-contained, offline HTML file."""
import base64
import mimetypes
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app"
def bundle(stem, images):
    html = (APP / f"{stem}.html").read_text()
    script = (APP / f"{stem}.js").read_text()
    for name in images:
        data = base64.b64encode((APP / name).read_bytes()).decode("ascii")
        url = f"data:{mimetypes.guess_type(name)[0]};base64,{data}"
        html = html.replace(name, url)
        script = script.replace(name, url)
    html = html.replace(f'<script src="{stem}.js"></script>', f"<script>{script}</script>")
    (ROOT / "offline" / f"{stem}.html").write_text(html)


bundle("autumn-film", (
    "assets/autumn-film/gate.jpg",
    "assets/autumn-film/hall.jpg",
    "../maps/censer-reference.jpg",
    "../characters/laypeople/ritual-woman-hall.png",
))
bundle("incense-shot", (
    "assets/incense-shot/court.jpg",
    "assets/incense-shot/grip.png",
    "assets/incense-shot/release.png",
))
