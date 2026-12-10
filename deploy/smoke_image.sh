#!/usr/bin/env bash
set -euo pipefail

image=${1:?Supply the CRM image reference}
stage=rutv-crm-smoke-$$-$RANDOM
site=crm-smoke.localhost
db_password=rutv-smoke-db
admin_password=rutv-smoke-admin
containers=("$stage-db" "$stage-redis" "$stage-backend" "$stage-websocket" "$stage-frontend")

cleanup() {
    local status=$?
    if (( status != 0 )); then
        docker logs --tail 40 "$stage-backend" 2>/dev/null || true
        docker logs --tail 40 "$stage-frontend" 2>/dev/null || true
    fi
    docker rm -fv "${containers[@]}" >/dev/null 2>&1 || true
    docker volume rm "$stage" >/dev/null 2>&1 || true
    docker network rm "$stage" >/dev/null 2>&1 || true
}
trap cleanup EXIT

docker image inspect "$image" >/dev/null 2>&1 || docker pull "$image"
docker network create --internal "$stage" >/dev/null
docker volume create "$stage" >/dev/null
docker run -d --name "$stage-db" --network "$stage" --network-alias db \
    -e "MARIADB_ROOT_PASSWORD=$db_password" -e 'MARIADB_ROOT_HOST=%' \
    mariadb:11.8 --character-set-server=utf8mb4 --collation-server=utf8mb4_unicode_ci >/dev/null
docker run -d --name "$stage-redis" --network "$stage" --network-alias redis redis:8.6-alpine >/dev/null

for attempt in {1..60}; do
    if docker exec "$stage-db" healthcheck.sh --connect --innodb_initialized >/dev/null 2>&1; then break; fi
    if (( attempt == 60 )); then docker logs "$stage-db"; exit 1; fi
    sleep 2
done

app=(docker run --rm --network "$stage" --volume "$stage:/home/frappe/frappe-bench/sites" "$image")
"${app[@]}" bench set-config -g db_host db
"${app[@]}" bench set-config -g redis_cache redis://redis:6379
"${app[@]}" bench set-config -g redis_queue redis://redis:6379
"${app[@]}" bench set-config -g redis_socketio redis://redis:6379
"${app[@]}" bench new-site "$site" --db-host db --db-root-password "$db_password" --admin-password "$admin_password" \
    --mariadb-user-host-login-scope '%' --install-app crm
"${app[@]}" bench --site "$site" install-app rutv_crm_pipeline
"${app[@]}" bench --site "$site" migrate --skip-search-index
"${app[@]}" bench --site "$site" execute rutv_crm_pipeline.site_metadata.execute
"${app[@]}" bench --site "$site" list-apps | grep -E '^rutv_crm_pipeline[[:space:]]'

# shellcheck disable=SC2016 # The container shell expands these variables.
"${app[@]}" bash -c '
set -euo pipefail
site=$1
db_password=$2
witness="sites/$site/public/files/rutv-smoke.txt"
printf "RuTV CRM smoke\n" > "$witness"
bench --site "$site" backup --with-files --compress
shopt -s nullglob
dumps=(sites/"$site"/private/backups/*-database.sql.gz)
(( ${#dumps[@]} == 1 ))
prefix="$PWD/${dumps[0]%-database.sql.gz}"
rm -- "$witness"
bench --site "$site" restore "$prefix-database.sql.gz" --db-root-password "$db_password" \
    --with-public-files "$prefix-files.tgz" --with-private-files "$prefix-private-files.tgz" --force
test "$(cat "$witness")" = "RuTV CRM smoke"
bench --site "$site" migrate --skip-search-index
' -- "$site" "$db_password"

runtime=(docker run -d --network "$stage" --volume "$stage:/home/frappe/frappe-bench/sites")
"${runtime[@]}" --name "$stage-backend" --network-alias backend "$image" >/dev/null
"${runtime[@]}" --name "$stage-websocket" --network-alias websocket "$image" node apps/frappe/socketio.js >/dev/null
"${runtime[@]}" --name "$stage-frontend" --network-alias frontend \
    -e BACKEND=backend:8000 -e SOCKETIO=websocket:9000 -e "FRAPPE_SITE_NAME_HEADER=$site" \
    "$image" nginx-entrypoint.sh >/dev/null

docker exec "$stage-frontend" env/bin/python -c '
import json
import time
from urllib.request import urlopen

def fetch(path):
    return urlopen("http://frontend:8080" + path, timeout=5).read()

for attempt in range(30):
    try:
        assert json.loads(fetch("/api/method/ping"))["message"] == "pong"
        manifest = json.loads(fetch("/assets/crm/frontend/rutv-crm.webmanifest"))
        assert manifest["name"] == "RuTV CRM"
        assert manifest["theme_color"] == "#171717" and manifest["background_color"] == "#ffffff"
        for icon in manifest["icons"]:
            assert fetch(icon["src"])
        assert fetch("/assets/crm/frontend/sw.js")
        assert fetch("/assets/crm/rutv-zadarma-v4.js")
        break
    except (OSError, AssertionError, ValueError):
        if attempt == 29:
            raise
        time.sleep(2)
'
printf 'Verified CRM install, migration, backup restoration, and frontend assets for %s.\n' "$image"
