"""Install the RuTV sources into the pinned upstream Bench and build CRM assets."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path


def build(source):
    bench = Path.cwd()
    crm = bench / "apps/crm"
    app = bench / "apps/rutv_crm_pipeline"
    upstream_patch = source / "deploy/patches/production.patch"

    subprocess.run(["git", "apply", "--whitespace=nowarn", upstream_patch], check=True)
    for repo_file, bench_file in json.loads((source / "deploy/frontend-files.json").read_text()).items():
        destination = bench / bench_file
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / repo_file, destination)

    package = app / "rutv_crm_pipeline"
    shutil.copytree(source / "rutv_crm_pipeline", package)
    shutil.copyfile(source / "pyproject.toml", app / "pyproject.toml")
    subprocess.run([sys.executable, "-m", "pip", "install", "--no-cache-dir", "--no-deps", "--editable", app], check=True)

    # The image's sites directory seeds new volumes; existing sites retain their app registry.
    apps = bench / "sites/apps.txt"
    registered = apps.read_text(encoding="utf-8").splitlines()
    apps.write_text("\n".join([*registered, "rutv_crm_pipeline"]) + "\n", encoding="utf-8")

    subprocess.run(["yarn", "build"], cwd=crm / "frontend", check=True,
                   env={**os.environ, "RAYON_NUM_THREADS": "2", "NODE_OPTIONS": "--max-old-space-size=2048"})
    public = crm / "crm/public/frontend"
    manifest_url = "/assets/crm/frontend/rutv-crm.webmanifest"
    manifest = json.loads((public / "rutv-crm.webmanifest").read_text())
    for icon in manifest["icons"]:
        relative = icon["src"].removeprefix("/assets/crm/")
        if not (crm / "crm/public" / relative).is_file():
            raise FileNotFoundError(f"PWA icon missing from the image: {relative}")
    shell = (public / "index.html").read_text()
    if manifest_url not in shell or "rutv-zadarma-v4.js" not in shell or not (public / "sw.js").is_file():
        raise RuntimeError("The generated CRM shell or service worker is incomplete")
    subprocess.run([sys.executable, "-c", "import rutv_crm_pipeline.hooks, rutv_crm_pipeline.deals"], check=True)


if __name__ == "__main__":
    build(Path(sys.argv[1]))
