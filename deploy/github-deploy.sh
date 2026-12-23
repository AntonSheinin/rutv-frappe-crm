#!/usr/bin/env bash
set -euo pipefail
umask 077

fail() {
    printf '%s\n' "$*" >&2
    exit 1
}

image_pattern='ghcr\.io/antonsheinin/rutv-frappe-crm@sha256:[0-9a-f]{64}'
[[ "${SSH_ORIGINAL_COMMAND:-}" =~ ^rutv-crm-deploy\ ($image_pattern)$ ]] ||
    fail 'This SSH key only permits RuTV CRM deployment.'
candidate=${BASH_REMATCH[1]}

cd /home/anton/rutv-crm
exec 9>>.deploy.lock
flock -n 9 || fail 'Could not acquire the production deployment lock.'
[[ ! -e recovery.env && ! -L recovery.env ]] ||
    fail "Unfinished deployment. Read $PWD/recovery.env before continuing."
for required in .env release.env; do
    [[ -f "$required" && -r "$required" ]] || fail "Missing or unreadable $PWD/$required."
done
for target in docker-compose.yml production.sh; do
    [[ ! -L "$target" && ( ! -e "$target" || -f "$target" ) ]] ||
        fail "Unexpected file type for $PWD/$target."
done

IFS= read -r registry_user && [[ "$registry_user" =~ ^[A-Za-z0-9][A-Za-z0-9-]*$ ]] ||
    fail 'Missing or invalid GHCR username.'
IFS= read -r registry_token && [[ -n "$registry_token" ]] || fail 'Missing GHCR token.'
IFS= read -r encoded_compose && [[ -n "$encoded_compose" ]] || fail 'Missing Compose file.'

staging=$(mktemp -d .incoming.XXXXXX)
trap 'rm -rf -- "$staging"' EXIT
printf '%s' "$encoded_compose" | base64 --decode > "$staging/docker-compose.yml"
base64 --decode > "$staging/production.sh"
[[ -s "$staging/docker-compose.yml" && -s "$staging/production.sh" ]] ||
    fail 'The uploaded Compose file and deployment script must be nonempty.'
bash -n "$staging/production.sh"
unset RUTV_CRM_IMAGE
docker compose --project-directory "$PWD" --env-file .env --env-file release.env \
    -f "$staging/docker-compose.yml" config --quiet >/dev/null 2>&1 ||
    fail 'The uploaded Compose file failed validation with the server settings.'

chmod 700 "$staging/production.sh"
mv -fT -- "$staging/docker-compose.yml" docker-compose.yml
mv -fT -- "$staging/production.sh" production.sh
rmdir -- "$staging"
trap - EXIT
printf 'Installed docker-compose.yml and production.sh from GitHub Actions.\n'
exec bash "$PWD/production.sh" "$candidate" < <(printf '%s\n' "$registry_user" "$registry_token")
