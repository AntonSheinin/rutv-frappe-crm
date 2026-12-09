import json
from pathlib import Path


dark = "#171717"
frontend = Path("apps/crm/frontend")
public = Path("apps/crm/crm/public/frontend")
manifest_url = "/assets/crm/frontend/rutv-crm.webmanifest"
theme_head = f'''<meta name="theme-color" content="{dark}">
<style>html, body {{ background-color: var(--rutv-window-color, {dark}); }}</style>
<script src="/assets/crm/rutv-brand/pwa-chrome-colors.js"></script>
'''


def replace(source, old, new):
    if source.count(old) != 1:
        raise RuntimeError(f"Expected exactly one occurrence of {old}")
    return source.replace(old, new, 1)


config = frontend / "vite.config.js"
source = replace(config.read_text(encoding="utf-8"), "          theme_color: '#ffffff',",
                 f"          theme_color: '{dark}',\n          background_color: '{dark}',")
for size in (192, 512):
    source = replace(source, f"icon-{size}-any.png", f"icon-{size}-maskable.png")
config.write_text(source, encoding="utf-8")

manifest = public / "rutv-crm.webmanifest"
settings = json.loads(manifest.read_text(encoding="utf-8"))
settings.update(theme_color=dark, background_color=dark)
for icon in settings["icons"]:
    icon["src"] = icon["src"].replace("-any.png", "-maskable.png")
manifest.write_text(json.dumps(settings, separators=(",", ":")), encoding="utf-8")

for page in (frontend / "index.html", public / "index.html", Path("apps/crm/crm/www/crm.html")):
    source = replace(page.read_text(encoding="utf-8"), '    <meta charset="UTF-8" />',
                     '    <meta charset="UTF-8" />\n' + theme_head)
    source = replace(source, "viewport-fit=cover maximum-scale", "viewport-fit=cover, maximum-scale")
    page.write_text(source.replace(manifest_url, manifest_url + "?v=launch2"), encoding="utf-8")

login = Path("apps/frappe/frappe/www/login.html")
source = replace(login.read_text(encoding="utf-8"), "{% block head_include %}\n",
                 "{% block head_include %}\n" + theme_head)
login.write_text(replace(source, manifest_url, manifest_url + "?v=launch2"), encoding="utf-8")
