import json
from pathlib import Path


frontend = Path("apps/crm/frontend")
public = Path("apps/crm/crm/public/frontend")
theme_color = "#171717"

config = frontend / "vite.config.js"
source = config.read_text(encoding="utf-8")
old = "          theme_color: '#ffffff',"
if source.count(old) != 1:
    raise RuntimeError("Unexpected PWA theme color")
config.write_text(source.replace(old, f"          theme_color: '{theme_color}',"), encoding="utf-8")

# Chrome can use the manifest color for the native bar even after the page
# applies its own theme. The separate background color paints the splash.
manifest = public / "rutv-crm.webmanifest"
settings = json.loads(manifest.read_text(encoding="utf-8"))
settings["theme_color"] = theme_color
manifest.write_text(json.dumps(settings, separators=(",", ":")), encoding="utf-8")

for page in (public / "index.html", Path("apps/crm/crm/www/crm.html"), Path("apps/frappe/frappe/www/login.html")):
    source = page.read_text(encoding="utf-8")
    old = "rutv-crm.webmanifest?v=payments-white2"
    if source.count(old) != 1:
        raise RuntimeError(f"Unexpected manifest link in {page}")
    page.write_text(source.replace(old, "rutv-crm.webmanifest?v=android-nav1"), encoding="utf-8")
