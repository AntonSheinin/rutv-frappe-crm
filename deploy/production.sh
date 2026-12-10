#!/usr/bin/env bash
set -euo pipefail
umask 077

image=${1:?Image digest required}
revision=${2:?Source commit required}
run_number=${3:?Workflow run number required}
run_attempt=${4:?Workflow run attempt required}
registry_user=${5:?Registry username required}

fail() {
    printf '%s\n' "$*" >&2
    exit 1
}

[[ "$image" =~ ^ghcr\.io/antonsheinin/rutv-frappe-crm@sha256:[0-9a-f]{64}$ ]] || fail 'Expected a RuTV CRM GHCR digest.'
[[ "$revision" =~ ^[0-9a-f]{40}$ ]] || fail 'Invalid source commit.'
[[ "$run_number" =~ ^[1-9][0-9]*$ && "$run_attempt" =~ ^[1-9][0-9]*$ ]] || fail 'Invalid workflow run.'
if ! IFS= read -r registry_token || [[ -z "$registry_token" ]]; then
    fail 'Registry token required on stdin.'
fi

cd /home/anton/frappe-crm
env_file=/home/anton/rutv-crm/.env
test -r "$env_file" || fail "Cannot read $env_file."
site=crm.rutv.co.il
release_dir=$PWD/pipeline-release
active=$release_dir/active-image.yaml
release="ghcr-$run_number-$run_attempt"
override=$release_dir/rollout-$release-images.yaml
migration_container=frappe-crm-migrate-$release
nginx_site=/etc/nginx/sites-available/$site
web=(backend frontend websocket)
jobs=(queue-short queue-long scheduler)
image_services=("${web[@]}" "${jobs[@]}" configurator)

exec 9>"$release_dir/.github-deploy.lock"
flock -n 9 || fail 'Another CRM deployment holds the lock.'
previous=$(readlink "$active")
if [[ "$previous" =~ ^rollout-ghcr-([0-9]+)-([0-9]+)-images\.yaml$ ]] &&
    (( run_number < BASH_REMATCH[1] || (run_number == BASH_REMATCH[1] && run_attempt <= BASH_REMATCH[2]) )); then
    fail "Release $release is older than or equal to the active release $previous."
fi
test -f "$active"
sudo -n cmp -s nginx-crm.conf "$nginx_site" || fail 'Production Nginx is in maintenance or its configuration has changed.'
sudo -n nginx -t

check_mount() {
    local container=$1 volume=$2 destination=$3
    test -n "$container" || fail "Missing running container for $destination."
    docker inspect --format '{{range .Mounts}}{{println .Name .Destination}}{{end}}' "$container" |
        grep -Fx "$volume $destination" >/dev/null || fail "Unexpected Docker mount at $destination."
}

# Use the running stack's Compose file list with the new deployment environment file.
backend=$(docker ps -q --filter label=com.docker.compose.project=frappe-crm \
    --filter label=com.docker.compose.service=backend --filter label=com.docker.compose.oneoff=False)
check_mount "$backend" frappe-crm_sites /home/frappe/frappe-bench/sites
compose_files_label=$(docker inspect --format '{{index .Config.Labels "com.docker.compose.project.config_files"}}' "$backend")
IFS=, read -r -a compose_files <<< "$compose_files_label"
if (( ${#compose_files[@]} < 2 )) || [[ "${compose_files[-1]}" != "$active" ]]; then
    fail 'The running backend does not identify the expected active Compose override.'
fi
unset 'compose_files[-1]'
compose=(docker compose --project-name frappe-crm --env-file "$env_file")
for file in "${compose_files[@]}"; do
    compose+=(-f "$file")
done

active_compose() {
    "${compose[@]}" -f "$active" "$@"
}

database=$(active_compose ps -q db)
check_mount "$database" frappe-crm_db-data /var/lib/mysql
[[ $(docker inspect --format '{{.State.Health.Status}}' "$database") == healthy ]] || fail 'Production MariaDB is unhealthy.'
active_compose exec -T backend bench --site "$site" list-apps </dev/null | grep -E '^rutv_crm_pipeline[[:space:]]' >/dev/null

# Carry over settings owned by the active override, including the card-vault mount.
python3 - "$env_file" "$active" "$override" "$image" "$revision" "${#image_services[@]}" \
    "${image_services[@]}" "${compose[@]}" <<'PY'
import json
from pathlib import Path
import subprocess
import sys

env_file, active, override, image, revision, service_count, *arguments = sys.argv[1:]
services = arguments[:int(service_count)]
compose = arguments[int(service_count):]

def config(*command):
    return json.loads(subprocess.check_output([*command, 'config', '--format', 'json']))

release = json.loads(subprocess.check_output([
    'docker', 'compose', '--env-file', env_file, '-f', active, 'config', '--format', 'json', '--no-interpolate',
    '--no-normalize', '--no-consistency', '--no-path-resolution', '--no-env-resolution',
]))
current = config(*compose, '-f', active)
for service in services:
    release['services'][service]['image'] = image
    current['services'][service]['image'] = image
Path(override).write_text(f'# Source commit: {revision}\n{json.dumps(release, indent=2)}\n', encoding='utf-8')
if config(*compose, '-f', override) != current:
    sys.exit('The proposed Compose release changes more than the selected CRM images.')
PY

# Keep the short-lived registry login separate from the host's Docker configuration.
(
    auth_dir=$(mktemp -d)
    trap 'rm -rf -- "$auth_dir"' EXIT
    auth=$(printf '%s:%s' "$registry_user" "$registry_token" | base64 -w0)
    printf '{"auths":{"ghcr.io":{"auth":"%s"}}}\n' "$auth" > "$auth_dir/config.json"
    docker --config "$auth_dir" pull "$image"
)
unset registry_token
[[ $(docker image inspect --format '{{index .Config.Labels "org.opencontainers.image.revision"}}' "$image") == "$revision" ]] || fail 'Image revision does not match the workflow commit.'

publish_nginx() {
    sudo -n install -m 0644 "$1" "$nginx_site" && sudo -n nginx -t && sudo -n systemctl reload nginx
}

check_http() {
    curl -fsS --retry 10 --retry-all-errors --retry-delay 2 --max-time 10 \
        -H "Host: $site" "http://127.0.0.1:8185$1"
}

start_flow() {
    local flow_status
    flow_status=$(active_compose exec -T backend bench flow-server status </dev/null) || return
    if [[ "$flow_status" == *'not running'* ]]; then
        active_compose exec -T backend bench flow-server start </dev/null
    fi
}

maintenance=0
migration_started=0
backup_stage=
finish() {
    local status=$?
    if [[ -n "$backup_stage" ]]; then
        docker exec "$backend" rm -r -- "$backup_stage" </dev/null || true
    fi
    if (( status != 0 && maintenance )); then
        if (( migration_started )); then
            publish_nginx nginx-crm-maintenance.conf || true
            docker stop "$migration_container" >/dev/null 2>&1 || true
            active_compose stop "${jobs[@]}" "${web[@]}" </dev/null || true
            printf 'Deployment failed after migration began. Check maintenance and migration container %s before recovery.\n' "$migration_container" >&2
            printf 'Previous override: %s\nBackup: %s\n' "$previous" "$backup_dir" >&2
        elif active_compose start "${web[@]}" </dev/null && start_flow &&
            active_compose start "${jobs[@]}" </dev/null && publish_nginx nginx-crm.conf; then
            printf 'Deployment stopped before migration. The previous release is back online.\n' >&2
        else
            printf 'Could not restore service before migration. Check production manually.\n' >&2
        fi
    fi
}
trap finish EXIT
trap 'exit 130' INT
trap 'exit 143' TERM HUP

maintenance=1
publish_nginx nginx-crm-maintenance.conf
active_compose stop "${jobs[@]}" frontend websocket </dev/null
docker exec "$backend" bench flow-server stop </dev/null

# Copy and verify a full backup outside Docker volumes before migrating.
mkdir -p "$release_dir/backups"
backup_dir=$(mktemp -d "$release_dir/backups/$release.XXXXXX")
backup_stage=$(docker exec "$backend" mktemp -d)
docker exec "$backend" bench --site "$site" backup --with-files --compress --ignore-backup-conf --backup-path "$backup_stage" </dev/null
docker cp "$backend:$backup_stage/." "$backup_dir/"
docker exec "$backend" rm -r -- "$backup_stage"
backup_stage=
shopt -s nullglob
database_backups=("$backup_dir/"*-database.sql.gz)
(( ${#database_backups[@]} == 1 )) || fail 'Expected one production database backup.'
backup_prefix=${database_backups[0]%-database.sql.gz}
for file in "$backup_prefix"-{database.sql.gz,files.tgz,private-files.tgz,site_config_backup.json}; do
    test -s "$file" || fail "Empty backup file: $file"
    if [[ "$file" == *.gz || "$file" == *.tgz ]]; then gzip -t -- "$file"; fi
done

active_compose stop backend </dev/null
migration_started=1
"${compose[@]}" -f "$override" run --rm --no-deps --pull never --name "$migration_container" -T backend bench --site "$site" migrate </dev/null

ln -sfnT "${override##*/}" "$release_dir/.active-$release"
mv -Tf "$release_dir/.active-$release" "$active"
active_compose up -d --no-deps --no-build --pull never --wait "${web[@]}" </dev/null
check_http /api/method/ping | python3 -c 'import json, sys; sys.exit(json.load(sys.stdin).get("message") != "pong")'
check_http /assets/crm/frontend/rutv-crm.webmanifest >/dev/null
start_flow
active_compose up -d --no-deps --no-build --pull never --wait "${jobs[@]}" </dev/null
publish_nginx nginx-crm.conf
maintenance=0
printf 'Deployed %s (%s). Previous override: %s. Backup: %s\n' "$image" "$revision" "$previous" "$backup_dir"
