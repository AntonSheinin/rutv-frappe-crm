#!/usr/bin/env bash
set -Eeuo pipefail
cd /home/anton/frappe-crm

site=crm.rutv.co.il
release=$PWD/pipeline-release
previous_tag=${1:-payment-control-r57}
next_tag=${2:-payment-control-sync-r57}
stage=$release/${3:-payment-control-sync-20261205}
active=$release/active-image.yaml
previous=$(readlink "$active")
candidate=rollout-$next_tag-images.yaml
image=rutv/frappe-crm-pipelines:16.5.0-$next_tag
nginx_site=/etc/nginx/sites-available/$site

flow() {
    docker run --rm --network frappe-crm_default --volumes-from frappe-crm-backend-1 \
        --mount "type=bind,src=$stage,dst=/tmp/rutv-release,readonly" \
        --entrypoint /home/frappe/frappe-bench/env/bin/python "$image" \
        /tmp/rutv-release/payment_control_apply.py "$1" "$2" /tmp/rutv-release/native-records.json
}

publish() {
    sudo -n install -m 0644 "$1" "$nginx_site"
    sudo -n nginx -t
    sudo -n systemctl reload nginx
}

switch_image() {
    ln -s "$1" "$release/.active-payment-control-$$"
    mv -Tf "$release/.active-payment-control-$$" "$active"
}

start_crm() {
    ./crm-compose up -d --no-build backend frontend websocket queue-short queue-long scheduler </dev/null
    curl -fsS --retry 8 --retry-delay 2 --retry-all-errors --max-time 8 -H "Host: $site" \
        http://127.0.0.1:8185/api/method/ping |
        python3 -c 'import json,sys; assert json.load(sys.stdin)["message"]=="pong"'
    local status
    status=$(./crm-compose exec -T backend bench flow-server status </dev/null)
    if [[ "$status" == *"not running"* ]]; then
        ./crm-compose exec -T backend bench flow-server start </dev/null
    fi
}

recover() {
    local code=$?
    trap - ERR
    if flow "$site" verify </dev/null; then
        switch_image "$candidate"
    else
        switch_image "$previous"
    fi
    start_crm
    publish nginx-crm.conf
    exit "$code"
}

test "$previous" = "rollout-$previous_tag-images.yaml"
test "$(docker image inspect --format '{{.Id}}' "$image")" = "$(cat "$stage/staging-verified-image")"
flow payment-control-staging.local verify </dev/null
sudo -n cmp nginx-crm.conf "$nginx_site"
sed "s/16.5.0-$previous_tag/16.5.0-$next_tag/g" \
    "$release/$previous" > "$release/$candidate"

trap recover ERR
publish nginx-crm-maintenance.conf
./crm-compose stop scheduler queue-short queue-long </dev/null
./crm-compose exec -T backend bench --site "$site" backup --ignore-backup-conf </dev/null
backup=$(./crm-compose exec -T backend bash -lc 'ls -t sites/crm.rutv.co.il/private/backups/*-database.sql.gz | head -1' </dev/null)
./crm-compose exec -T backend test -s "$backup" </dev/null
./crm-compose exec -T backend chmod 600 "$backup" </dev/null
flow "$site" apply </dev/null
switch_image "$candidate"
start_crm
flow "$site" verify </dev/null
publish nginx-crm.conf
trap - ERR
printf '%s\n' 'Payment Control automation is active.'
