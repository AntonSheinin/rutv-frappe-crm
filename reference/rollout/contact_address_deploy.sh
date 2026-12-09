#!/usr/bin/env bash
set -Eeuo pipefail
cd /home/anton/frappe-crm

site=crm.rutv.co.il
release=$PWD/pipeline-release
bundle=$release/contact-address-20261206
image=rutv/frappe-crm-pipelines:16.5.0-contact-additional-address-r57

address_config() {
    docker run --rm --pull never --network frappe-crm_default --volumes-from frappe-crm-backend-1 \
        --mount "type=bind,src=$bundle,dst=/tmp/rutv-release,readonly" \
        --entrypoint /home/frappe/frappe-bench/env/bin/python "$image" \
        /tmp/rutv-release/contact_address_apply.py "$1" "$2"
}

test "$(readlink "$release/active-image.yaml")" = rollout-deal-contact-name-r57-images.yaml
test "$(docker image inspect --format '{{.Id}}' "$image")" = "$(cat "$bundle/staging-verified-image")"
address_config contact-address-staging.local verify
./crm-compose exec -T backend bench --site "$site" backup --ignore-backup-conf </dev/null
backup=$(./crm-compose exec -T backend bash -lc 'ls -t sites/crm.rutv.co.il/private/backups/*-database.sql.gz | head -1')
./crm-compose exec -T backend test -s "$backup"
./crm-compose exec -T backend chmod 600 "$backup"
address_config "$site" apply
bash "$bundle/date_display_deploy.sh" deal-contact-name-r57 contact-additional-address-r57
address_config "$site" verify
