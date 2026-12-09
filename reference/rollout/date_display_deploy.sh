#!/usr/bin/env bash
set -Eeuo pipefail
cd /home/anton/frappe-crm
site=crm.rutv.co.il
release=$PWD/pipeline-release
active=$release/active-image.yaml
previous_tag=${1:-bitrix-import-r57}
next_tag=${2:-date-display-r57}
previous=rollout-$previous_tag-images.yaml
next=rollout-$next_tag-images.yaml
nginx_site=/etc/nginx/sites-available/$site

test "$(readlink "$active")" = "$previous"
sudo -n cmp nginx-crm.conf "$nginx_site"
docker image inspect "rutv/frappe-crm-pipelines:16.5.0-$next_tag" --format '{{.Id}}'
sed "s/16.5.0-$previous_tag/16.5.0-$next_tag/g" "$release/$previous" > "$release/$next"

publish() {
    sudo -n install -m 0644 "$1" "$nginx_site"
    sudo -n nginx -t
    sudo -n systemctl reload nginx
}

switch_image() {
    ln -s "$1" "$release/.active-image-$$"
    mv -Tf "$release/.active-image-$$" "$active"
}

start_crm() {
    ./crm-compose up -d --no-build backend frontend websocket queue-short queue-long scheduler </dev/null
    curl -fsS --retry 8 --retry-delay 2 --retry-all-errors --max-time 8 -H "Host: $site" http://127.0.0.1:8185/api/method/ping |
        python3 -c 'import json,sys; assert json.load(sys.stdin)["message"] == "pong"'
    local status
    status=$(./crm-compose exec -T backend bench flow-server status </dev/null)
    if [[ "$status" == *"not running"* ]]; then
        ./crm-compose exec -T backend bench flow-server start </dev/null
    fi
}

rollback() {
    local code=$?
    trap - ERR
    switch_image "$previous"
    start_crm || true
    publish nginx-crm.conf
    exit "$code"
}

trap rollback ERR
publish nginx-crm-maintenance.conf
switch_image "$next"
start_crm
publish nginx-crm.conf
trap - ERR
