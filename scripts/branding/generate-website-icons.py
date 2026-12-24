"""Package the shared website and app artwork; requires Python Pillow.

No recoloring, redrawing, or background removal. The black artwork is contained
and centered on a square black canvas so Apple icons are fully opaque.
"""
from pathlib import Path
from PIL import Image, ImageOps
import base64
import hashlib
import json

root = Path(__file__).resolve().parents[2]
public = root / "artifacts/ea-cloud/public"
source = public / "ea-cloud-nav-logo.png"
version = hashlib.sha256(source.read_bytes()).hexdigest()[:12]
artwork = Image.open(source).convert("RGB")


def icon(size):
    fitted = ImageOps.contain(artwork, (size, size), Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", (size, size), "black")
    canvas.paste(fitted, ((size - fitted.width) // 2, (size - fitted.height) // 2))
    return canvas


for size in (16, 32, 48, 180, 192, 512):
    icon(size).save(public / f"ea-cloud-icon-{size}.png", optimize=True)
icon(48).save(public / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])
icon(180).save(public / "apple-touch-icon.png", optimize=True)
# Keep the old well-known SVG URL valid, but remove its orange placeholder.
encoded = base64.b64encode((public / "ea-cloud-icon-192.png").read_bytes()).decode()
(public / "favicon.svg").write_text(
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 192 192">'
    f'<image width="192" height="192" href="data:image/png;base64,{encoded}"/>'
    '</svg>\n'
)
manifest = {
    "name": "EA Host", "short_name": "EA Host", "start_url": "/", "display": "browser",
    "icons": [{"src": f"/ea-cloud-icon-{s}.png?v={version}", "sizes": f"{s}x{s}", "type": "image/png", "purpose": "any"} for s in (192, 512)],
}
(public / "site.webmanifest").write_text(json.dumps(manifest, indent=2) + "\n")

# The web app keeps its existing installation ID, scope, start URL and icon paths.
import re
app = root / "artifacts/ea-app/public"
(app / "favicon.svg").write_bytes((public / "favicon.svg").read_bytes())
for size in (192, 512):
    (app / f"icons/android-cloud-{size}.png").write_bytes(
        (public / f"ea-cloud-icon-{size}.png").read_bytes()
    )
# Fit every corner inside Android's central 80%-diameter safe circle.
maskable = Image.new("RGB", (512, 512), "black")
maskable.paste(icon(288), (112, 112))
maskable.save(app / "icons/android-cloud-maskable-512.png", optimize=True)
app_manifest = app / "manifest.webmanifest"
data = json.loads(app_manifest.read_text())
data["name"] = data["short_name"] = "EA Host"
for item in data["icons"]:
    item["src"] = item["src"].split("?")[0] + "?v=" + version
app_manifest.write_text(json.dumps(data, indent=2) + "\n")
for entry in (public.parent / "index.html", app.parent / "index.html"):
    html = re.sub(
        r'((?:favicon\.(?:ico|svg)|ea-cloud-icon-\d+\.png|apple-touch-icon\.png|(?:site|manifest)\.webmanifest))(?:\?v=[a-z0-9]+)?(?=")',
        lambda match: match[1] + "?v=" + version,
        entry.read_text(),
    )
    entry.write_text(html)
print(f"Generated EA Host website and application icons, cache version {version}")
