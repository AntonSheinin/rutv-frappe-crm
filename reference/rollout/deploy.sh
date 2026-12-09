#!/usr/bin/env bash
set -Eeuo pipefail
cd /home/anton/frappe-crm
site=crm.rutv.co.il
release=$PWD/pipeline-release
stage=$release/rollout-r57
nginx_site=/etc/nginx/sites-available/$site
active=$release/active-image.yaml
previous=$(readlink "$active")
test "$previous" = rollout-r56-images.yaml
sed 's/16.5.0-r56/16.5.0-r57/g' "$release/$previous" > "$release/rollout-r57-images.yaml"
sudo -n cmp nginx-crm.conf "$nginx_site"
docker image inspect rutv/frappe-crm-pipelines:16.5.0-r57 --format "{{.Id}}"

publish() {
  sudo -n install -m 0644 "$1" "$nginx_site"
  sudo -n nginx -t
  sudo -n systemctl reload nginx
}
switch_image() {
  ln -s "$1" "$release/.active-image-$$"
  mv -Tf "$release/.active-image-$$" "$active"
}
loopback_ping() {
  curl -fsS --retry 6 --retry-delay 2 --retry-all-errors --max-time 8 -H "Host: $site" http://127.0.0.1:8185/api/method/ping |
    python3 -c 'import json,sys; assert json.load(sys.stdin)["message"]=="pong"'
}
start_flow() {
  local status
  status=$(./crm-compose exec -T backend bench flow-server status </dev/null)
  if [[ "$status" == *"not running"* ]]; then
    ./crm-compose exec -T backend bench flow-server start </dev/null
  fi
}

rollback() {
  local code=$?
  trap - ERR
  echo "Release failed with exit code $code. Restoring the previous release." >&2
  switch_image "$previous"
  ./crm-compose up -d --no-build backend frontend websocket </dev/null
  loopback_ping
  start_flow
  ./crm-compose up -d --no-build queue-short queue-long scheduler </dev/null
  publish nginx-crm.conf
  exit "$code"
}

trap rollback ERR
publish nginx-crm-maintenance.conf
./crm-compose stop scheduler queue-short queue-long </dev/null
./crm-compose exec -T backend bench --site "$site" backup --with-files </dev/null
database_backup=$(./crm-compose exec -T backend bash -lc 'readlink -f "$(ls -t sites/crm.rutv.co.il/private/backups/*-database.sql.gz | head -1)"' </dev/null)
./crm-compose exec -T backend test -s "$database_backup" </dev/null
./crm-compose exec -T backend chmod 600 "$database_backup" </dev/null
snapshot=$(./crm-compose exec -T backend env/bin/python - "$site" < "$stage/counts.py")

switch_image rollout-r57-images.yaml
./crm-compose up -d --no-build backend frontend websocket </dev/null
loopback_ping
start_flow
./crm-compose exec -T backend env/bin/python - "$site" "$snapshot" < "$stage/verify.py"
./crm-compose up -d --no-build queue-short queue-long scheduler </dev/null
publish nginx-crm.conf
trap - ERR
echo "Production release is active."
