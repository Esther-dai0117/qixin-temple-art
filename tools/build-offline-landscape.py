"""Build the single-file 3D release candidate from this checkout."""

import base64
import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / 'app'


def data_url(mime, content):
    return f'data:{mime};base64,' + base64.b64encode(content).decode('ascii')


def build():
    html = (APP / 'landscape.html').read_text(encoding='utf-8')
    entry = (APP / 'landscape.js').read_text(encoding='utf-8')
    modules = {
        'three': 'lib/three.module.js',
        'three/addons/OrbitControls.js': 'lib/OrbitControls.js',
        'three/addons/GLTFLoader.js': 'lib/GLTFLoader.js',
        'qixin/geometry': 'lib/BufferGeometryUtils.js',
        'qixin/gait': 'elder-gait.js',
        'qixin/ritual': 'lay-ritual.js',
        'qixin/visits': 'temple-visits.js',
        'qixin/encounters': 'landscape-encounters.js',
        'qixin/weather': 'landscape-weather.js',
        'qixin/pond': 'landscape-pond.js',
        'qixin/routes': 'visitor-routes.js',
    }
    imports = {}
    for name, filename in modules.items():
        code = (APP / filename).read_text(encoding='utf-8')
        if filename == 'lib/GLTFLoader.js':
            code = code.replace("'./BufferGeometryUtils.js'", "'qixin/geometry'")
        imports[name] = data_url('text/javascript', code.encode('utf-8'))
        if name.startswith('qixin/'):
            entry = entry.replace(f"'./{filename}'", f"'{name}'")

    assets = ['out_temple/temple.glb', 'characters/elder/3d/elder.glb']
    for role in ('man', 'woman'):
        for pose in ('', '-palms', '-kneel', '-sit'):
            assets.append(f'characters/laypeople/3d/{role}{pose}.glb')
    embedded = []
    for path in assets:
        data = base64.b64encode((ROOT / path).read_bytes()).decode('ascii')
        embedded.append(f'<script type="application/octet-stream" id="../{path}">{data}</script>')

    import_map = '<script type="importmap">' + json.dumps({'imports': imports}) + '</script>'
    html = re.sub(r'<script type="importmap">.*?</script>', lambda _: import_map, html, count=1, flags=re.S)
    html = html.replace('../maps/plaque.png', data_url('image/png', (ROOT / 'maps/plaque.png').read_bytes()))
    html = html.replace('<a href="./index.html?sample=1">老和尚樣段</a>', '')
    html = html.replace('<script type="module" src="./landscape.js"></script>',
                        '\n'.join(embedded) + f'\n<script type="module">\n{entry}</script>')
    (ROOT / 'offline' / 'landscape.html').write_text(html, encoding='utf-8')


if __name__ == '__main__':
    build()
