import json
from pathlib import Path


brand = "/assets/crm/rutv-brand/"
manifest_url = "/assets/crm/frontend/rutv-crm.webmanifest"
frontend = Path("apps/crm/frontend")
public = Path("apps/crm/crm/public/frontend")


def icon_url(size, purpose):
    return f"{brand}payments-launch-{size}-{purpose}.png"


config = frontend / "vite.config.js"
source = config.read_text(encoding="utf-8")
for size in (192, 512):
    for purpose in ("any", "maskable"):
        old = f"""src: '{brand}icon-{size}-maskable.png',
              sizes: '{size}x{size}',
              type: 'image/png',
              purpose: '{purpose}',"""
        if source.count(old) != 1:
            raise RuntimeError(f"Unexpected icon definition for {size} {purpose}")
        source = source.replace(old, old.replace(f"{brand}icon-{size}-maskable.png", icon_url(size, purpose)), 1)
config.write_text(source, encoding="utf-8")

manifest = public / "rutv-crm.webmanifest"
settings = json.loads(manifest.read_text(encoding="utf-8"))
for icon in settings["icons"]:
    icon["src"] = icon_url(int(icon["sizes"].split("x")[0]), icon["purpose"])
manifest.write_text(json.dumps(settings, separators=(",", ":")), encoding="utf-8")

logo = f"{brand}payments-rutv-logo.png"
for page in (frontend / "index.html", public / "index.html", Path("apps/crm/crm/www/crm.html")):
    source = page.read_text(encoding="utf-8")
    app_root = '<div id="app" class="h-full"></div>'
    if source.count(app_root) != 1:
        raise RuntimeError(f"Unexpected CRM root in {page}")
    source = source.replace(app_root, f'''<div id="app" class="h-full">
      <div aria-hidden="true" style="display:grid;min-height:100%;place-items:center">
        <img src="{logo}" alt="" width="96" height="96" style="object-fit:contain">
      </div>
    </div>''')
    source = source.replace(f"{brand}icon-192-any.png", icon_url(192, "any"))
    page.write_text(source.replace(manifest_url + "?v=launch2", manifest_url + "?v=payments-logo1"), encoding="utf-8")

login = Path("apps/frappe/frappe/www/login.html")
source = login.read_text(encoding="utf-8")
old = '<img class="app-logo" src="{{ logo }}">'
if source.count(old) != 1:
    raise RuntimeError("Unexpected sign-in logo")
source = source.replace(old, f'<img class="app-logo" src="{logo}" alt="RuTV" style="object-fit:contain">')
login.write_text(source.replace(manifest_url + "?v=launch2", manifest_url + "?v=payments-logo1"), encoding="utf-8")
