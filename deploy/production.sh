#!/usr/bin/env bash
set -euo pipefail
umask 077

fail() {
    printf '%s\n' "$*" >&2
    exit 1
}

image_pattern='ghcr\.io/antonsheinin/rutv-frappe-crm@sha256:[0-9a-f]{64}'
if [[ -n ${SSH_ORIGINAL_COMMAND+x} ]]; then
    if [[ "$SSH_ORIGINAL_COMMAND" == 'bash /home/anton/rutv-crm/production.sh --preflight' ]]; then
        set -- --preflight
    elif [[ "$SSH_ORIGINAL_COMMAND" =~ ^bash\ /home/anton/rutv-crm/production\.sh\ ($image_pattern)$ ]]; then
        set -- "${BASH_REMATCH[1]}"
    else
        fail 'This SSH key only permits RuTV CRM deployment or preflight.'
    fi
fi
[[ $# == 1 ]] || fail 'Supply --preflight or one GHCR image reference pinned by digest.'
candidate=$1
[[ "$candidate" == --preflight || "$candidate" =~ ^$image_pattern$ ]] ||
    fail 'Expected --preflight or a RuTV CRM image reference pinned by digest.'

pull_candidate() (
    local registry_user registry_token auth_dir
    if [[ -t 0 ]] || ! IFS= read -r registry_user; then
        docker pull "$candidate"
        return
    fi
    [[ "$registry_user" =~ ^[A-Za-z0-9][A-Za-z0-9-]*$ ]] ||
        fail 'Invalid GHCR username.'
    IFS= read -r registry_token && [[ -n "$registry_token" ]] || fail 'Missing GHCR token.'
    auth_dir=$(mktemp -d)
    trap 'rm -rf -- "$auth_dir"' EXIT
    printf '%s\n' "$registry_token" |
        docker --config "$auth_dir" login ghcr.io --username "$registry_user" --password-stdin
    unset registry_token
    docker --config "$auth_dir" pull "$candidate"
)

cd /home/anton/rutv-crm
exec 9>.deploy.lock
flock -n 9 || fail 'Could not acquire the production deployment lock.'
for required in docker-compose.yml .env release.env; do
    [[ -f "$required" && -r "$required" ]] || fail "Missing or unreadable $PWD/$required."
done
[[ ! -e recovery.env && ! -L recovery.env ]] ||
    fail "Unfinished deployment. Read $PWD/recovery.env before continuing."

unset RUTV_CRM_IMAGE
compose=(docker compose --env-file .env --env-file release.env -f docker-compose.yml)
web=(backend websocket frontend)
workers=(queue-short queue-long)
jobs=("${workers[@]}" scheduler)
app=("${web[@]}" "${jobs[@]}")
up=(up -d --no-deps --no-build --pull never --wait --wait-timeout 60)
migration_container=rutv-crm-production-migrate
migration_filter="name=^/${migration_container}$"

settings=$("${compose[@]}" config --format json | python3 -c '
import json, sys
c = json.load(sys.stdin)
s = c["services"]
print(
    s["backend"]["image"], s["frontend"]["environment"]["FRAPPE_SITE_NAME_HEADER"],
    c["volumes"]["sites"]["name"], c["volumes"]["db-data"]["name"],
    s["db"]["container_name"], s["db"]["image"],
    s["configurator"]["environment"]["DB_HOST"], c["networks"]["default"]["name"],
)
')
read -r previous site sites_volume db_volume db_name db_image db_host network <<< "$settings"
backend=$("${compose[@]}" ps -q backend)
database=$("${compose[@]}" ps -q db)
[[ -n "$backend" && -n "$database" ]] || fail 'Production backend and database must be running.'

check_mount() {
    docker inspect --format '{{range .Mounts}}{{println .Name .Destination}}{{end}}' "$1" |
        grep -Fx "$2 $3" >/dev/null || fail "Unexpected mount at $3."
}
check_mount "$backend" "$sites_volume" /home/frappe/frappe-bench/sites
check_mount "$database" "$db_volume" /var/lib/mysql
[[ $(docker inspect --format '{{.Name}}' "$database") == "/$db_name" ]] ||
    fail "Complete the one-time database container rename to $db_name before deploying."
[[ $(docker inspect --format '{{.Image}}' "$backend") == "$(docker image inspect --format '{{.Id}}' "$previous")" ]] ||
    fail 'The active image differs from the running backend.'
[[ $(docker inspect --format '{{.Config.Image}} {{.State.Health.Status}}' "$database") == "$db_image healthy" ]] ||
    fail 'Production MariaDB is unhealthy or uses a different image.'
for container in "$backend" "$database"; do
    docker inspect --format '{{range $name, $_ := .NetworkSettings.Networks}}{{println $name}}{{end}}' "$container" |
        grep -Fx "$network" >/dev/null || fail 'Unexpected production network.'
done
"${compose[@]}" exec -T backend env/bin/python -c '
import json, re, sys
from pathlib import Path

site, expected_host = sys.argv[1:]
if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.-]*", site):
    sys.exit("Invalid site name.")
sites = Path("sites")
common = json.loads((sites / "common_site_config.json").read_text())
local = json.loads((sites / site / "site_config.json").read_text())
if (common | local).get("db_host") != expected_host:
    sys.exit("Unexpected site database host.")
' "$site" "$db_host" </dev/null
"${compose[@]}" exec -T backend bench --site "$site" list-apps </dev/null |
    grep -E '^rutv_crm_pipeline[[:space:]]' >/dev/null || fail 'RuTV app is missing from the configured site.'

existing_migration=$(docker container ls --all --filter "$migration_filter" --format '{{.ID}}')
[[ -z "$existing_migration" ]] || fail "Review the existing migration container $migration_container before deploying."
if [[ "$candidate" == --preflight ]]; then
    printf 'Production preflight passed for %s using the running image %s.\n' "$site" "$previous"
    exit 0
fi
pull_candidate

flow_running() {
    local status
    status=$("${compose[@]}" exec -T backend bench flow-server status </dev/null) || return
    [[ "$status" == *running* && "$status" != *'not running'* ]]
}

check_web() {
    local address
    address=$("${compose[@]}" port frontend 8080) || return
    curl -fsS --retry 10 --retry-all-errors --retry-delay 2 --max-time 10 \
        -H "Host: $site" "http://$address/api/method/ping" |
        python3 -c 'import json, sys; sys.exit(json.load(sys.stdin).get("message") != "pong")' || return
    curl -fsS --max-time 10 -H "Host: $site" "http://$address/assets/crm/frontend/rutv-crm.webmanifest" >/dev/null
}

start_release() {
    "${compose[@]}" "${up[@]}" "${web[@]}" </dev/null &&
        check_web &&
        (flow_running || "${compose[@]}" exec -T backend bench flow-server start </dev/null) &&
        flow_running &&
        "${compose[@]}" "${up[@]}" "${jobs[@]}" </dev/null
}

phase=preflight
state_temp=
write_recovery() {
    state_temp=$(mktemp .recovery.XXXXXX)
    {
        printf 'RECOVERY_PHASE=%s\nSITE=%s\n' "$1" "$site"
        printf 'PREVIOUS_IMAGE=%s\nCANDIDATE_IMAGE=%s\n' "$previous" "$candidate"
        printf 'MIGRATION_CONTAINER=%s\n' "$migration_container"
    } > "$state_temp"
    mv -f -- "$state_temp" recovery.env
    state_temp=
    phase=$1
}

finish() {
    local result=$?
    local running_migration
    trap '' INT TERM HUP
    [[ -z "$state_temp" ]] || rm -f -- "$state_temp" || true
    if (( result == 0 )); then return; fi

    case "$phase" in
        shutdown)
            if start_release; then
                printf 'Deployment stopped before migration. The previous release is online.\n' >&2
                rm -f -- recovery.env || printf 'Could not remove %s/recovery.env.\n' "$PWD" >&2
            else
                printf 'Could not restart the previous release. Check production manually.\n' >&2
            fi
            ;;
        migration|activation)
            if ! running_migration=$(docker container ls --filter "$migration_filter" --format '{{.ID}}') ||
                { [[ -n "$running_migration" ]] && ! docker container stop --time 30 "$running_migration" >/dev/null; }; then
                printf 'Could not confirm that %s has stopped.\n' "$migration_container" >&2
            fi
            "${compose[@]}" stop "${app[@]}" </dev/null ||
                printf 'Could not stop all CRM application services.\n' >&2
            printf 'Deployment failed during %s. See %s/recovery.env and inspect %s before recovery.\n' \
                "$phase" "$PWD" "$migration_container" >&2
            ;;
    esac
}
trap finish EXIT
trap 'exit 130' INT
trap 'exit 143' TERM HUP

write_recovery shutdown
"${compose[@]}" stop frontend websocket scheduler </dev/null
backend_stopped=false
flow_status=$("${compose[@]}" exec -T backend bench flow-server status </dev/null)
if [[ "$flow_status" != *'not running'* ]]; then
    ps_path=$("${compose[@]}" exec -T backend sh -c 'command -v ps || true' </dev/null)
    if [[ -n "$ps_path" ]]; then
        "${compose[@]}" exec -T backend bench flow-server stop </dev/null
    else
        printf 'The running backend has no ps. Stopping the backend container to stop its flow server.\n'
        "${compose[@]}" stop backend </dev/null
        backend_stopped=true
    fi
fi
worker_ids=$("${compose[@]}" ps -q "${workers[@]}")
"${compose[@]}" stop --timeout 300 "${workers[@]}" </dev/null
while IFS= read -r worker; do
    [[ -z "$worker" || $(docker inspect --format '{{.State.ExitCode}}' "$worker") == 0 ]] ||
        fail "A CRM worker did not stop gracefully: $worker"
done <<< "$worker_ids"
if [[ "$backend_stopped" == false ]]; then
    "${compose[@]}" stop backend </dev/null
fi

write_recovery migration
RUTV_CRM_IMAGE=$candidate "${compose[@]}" run --detach --no-deps --pull never -T \
    --name "$migration_container" backend bench --site "$site" migrate </dev/null
# Bash can handle termination signals while read waits for the detached container.
read -r migration_status < <(docker container wait "$migration_container")
docker container logs "$migration_container"
[[ "$migration_status" == 0 ]] || fail "Migration exited with status $migration_status."

write_recovery activation
state_temp=$(mktemp .release.XXXXXX)
printf 'RUTV_CRM_IMAGE=%s\n' "$candidate" > "$state_temp"
mv -f -- "$state_temp" release.env
state_temp=
start_release

phase=complete
if ! docker container rm "$migration_container" >/dev/null; then
    printf 'Release is healthy. Could not remove %s. See %s/recovery.env.\n' "$migration_container" "$PWD" >&2
elif ! rm -- recovery.env; then
    printf 'Release is healthy. Could not clear %s/recovery.env.\n' "$PWD" >&2
fi
printf 'Deployed %s. Previous image: %s\n' "$candidate" "$previous"
