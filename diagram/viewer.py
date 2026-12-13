"""Build a script-free HTML viewer beside a light and dark diagram pair."""

from html import escape
from pathlib import Path
from urllib.parse import quote
from xml.etree import ElementTree


def viewer(source):
    light = Path(source)
    dark = light.with_name(light.stem + "-dark.svg")
    if light.suffix != ".svg" or not all(p.is_file() for p in (light, dark)):
        raise ValueError("give the light SVG path and keep its -dark.svg file beside it")
    root = ElementTree.parse(light).getroot()
    title = escape(root.findtext("{*}title") or light.stem)
    pictures = []
    for theme, file in (("light", light), ("dark", dark)):
        url = quote(file.name)
        pictures.append(
            f'<div class="{theme}"><a href="{url}">Open full size ↗</a>'
            f'<div class="canvas"><object type="image/svg+xml" data="{url}" '
            f'aria-label="{title}">{title}</object></div></div>'
        )
    return f"""<!doctype html>
<html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
body{{margin:0 auto;padding:16px;max-width:1200px;font:16px system-ui;background:#101620;color:#eef5ff}}
h1{{font-size:1.25rem}} label{{margin-right:1rem}} a{{color:#9ddaff}}
.canvas{{margin-top:1rem;overflow:auto;border-radius:12px}}
object{{display:block;width:100%}}
#zoom:checked~div object{{min-width:1450px}}
#theme:checked~.dark,#theme:not(:checked)~.light{{display:none}}
body>div{{margin-top:1rem}}
</style>
<h1>{title}</h1>
<input id="theme" type="checkbox"><label for="theme">Light diagram</label>
<input id="zoom" type="checkbox"><label for="zoom">Enlarge</label>
{"".join(pictures)}
</html>
"""
