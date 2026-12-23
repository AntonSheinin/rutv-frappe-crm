"""Install the RuTV sources into the pinned upstream Bench and build CRM assets."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path


def build(source):
    bench = Path.cwd()
    app = bench / "apps/rutv_crm_pipeline"
    deploy = source / "deploy"

    subprocess.run(["git", "apply", "--whitespace=nowarn", deploy / "patches/production.patch"], check=True)
    frontend_files = json.loads((deploy / "frontend-files.json").read_text(encoding="utf-8"))
    for repo_file, bench_file in frontend_files.items():
        destination = bench / bench_file
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / repo_file, destination)

    shutil.copytree(source / "rutv_crm_pipeline", app / "rutv_crm_pipeline")
    shutil.copyfile(source / "pyproject.toml", app / "pyproject.toml")
    subprocess.run([sys.executable, "-m", "pip", "install", "--no-cache-dir", "--no-deps", "--editable", app], check=True)

    # The image's sites directory seeds new volumes; existing sites retain their app registry.
    apps = bench / "sites/apps.txt"
    registered = apps.read_text(encoding="utf-8").splitlines()
    apps.write_text("\n".join([*registered, "rutv_crm_pipeline"]) + "\n", encoding="utf-8")

    subprocess.run(
        ["yarn", "build"],
        cwd=bench / "apps/crm/frontend",
        env={**os.environ, "RAYON_NUM_THREADS": "2", "NODE_OPTIONS": "--max-old-space-size=2048"},
        check=True,
    )


if __name__ == "__main__":
    build(Path(sys.argv[1]))
