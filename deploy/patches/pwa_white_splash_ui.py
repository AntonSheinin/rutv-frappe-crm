import json
from pathlib import Path


frontend = Path("apps/crm/frontend")
public = Path("apps/crm/crm/public/frontend")

config = frontend / "vite.config.js"
source = config.read_text(encoding="utf-8")
for key in ("background_color", "theme_color"):
    old = f"{key}: '#171717'"
    if source.count(old) != 1:
        raise RuntimeError(f"Unexpected manifest value for {key}")
    source = source.replace(old, f"{key}: '#ffffff'")
config.write_text(source.replace("payments-launch-", "payments-white-"), encoding="utf-8")

manifest = public / "rutv-crm.webmanifest"
settings = json.loads(manifest.read_text(encoding="utf-8"))
settings.update(theme_color="#ffffff", background_color="#ffffff")
for icon in settings["icons"]:
    icon["src"] = icon["src"].replace("payments-launch-", "payments-white-")
manifest.write_text(json.dumps(settings, separators=(",", ":")), encoding="utf-8")


def update_common(source):
    return (source.replace("?v=payments-logo1", "?v=payments-white2")
            .replace("/pwa-chrome-colors.js", "/pwa-chrome-colors.js?v=white2")
            .replace("payments-launch-192-any.png", "payments-white-192-any.png"))


for page in (frontend / "index.html", public / "index.html", Path("apps/crm/crm/www/crm.html")):
    source = update_common(page.read_text(encoding="utf-8"))
    old = 'aria-hidden="true" style="display:grid;min-height:100%;place-items:center"'
    if source.count(old) != 1:
        raise RuntimeError(f"Unexpected startup markup in {page}")
    source = (source.replace(old, 'id="rutv-startup" aria-hidden="true" style="display:grid;min-height:100dvh;place-items:center;background:#fff"')
              .replace('width="96" height="96" style="object-fit:contain"', 'width="300" height="300" style="display:block;width:min(62.5vw, 320px);height:auto;object-fit:contain"')
              .replace('<html class="h-full"', '<html data-rutv-starting class="h-full"')
              .replace('<meta name="theme-color" content="#171717">', '<meta name="theme-color" content="#ffffff">'))
    page.write_text(source, encoding="utf-8")

login = Path("apps/frappe/frappe/www/login.html")
login.write_text(update_common(login.read_text(encoding="utf-8")), encoding="utf-8")
