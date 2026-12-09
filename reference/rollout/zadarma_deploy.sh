#!/usr/bin/env bash
set -Eeuo pipefail

cd /home/anton/frappe-crm
site=crm.rutv.co.il
release=$PWD/pipeline-release
active=$release/active-image.yaml
nginx_site=/etc/nginx/sites-available/$site
previous=${1:?Expected current image override}
next=${2:?New image override}
mode=${3:-initial}
[[ "$mode" == initial || "$mode" == phone-ui || "$mode" == address-ui ]]

exec 9>"$release/.deploy.lock"
flock -n 9
test "$(readlink "$active")" = "$previous"
test -s "$release/$next"
sudo -n cmp nginx-crm.conf "$nginx_site"

publish() {
  sudo -n install -m 0644 "$1" "$nginx_site"
  sudo -n nginx -t
  sudo -n systemctl reload nginx
}

switch_image() {
  ln -s "$1" "$release/.active-zadarma-$$"
  mv -Tf "$release/.active-zadarma-$$" "$active"
}

request() {
  curl -fsS --retry 8 --retry-delay 2 --retry-all-errors --max-time 8 \
    -H "Host: $site" "http://127.0.0.1:8185/$1"
}

ping_crm() {
  request api/method/ping | python3 -c 'import json,sys; assert json.load(sys.stdin)["message"]=="pong"'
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
  echo "Zadarma release failed. Restoring the CRM image." >&2
  if [[ "$(readlink "$active")" == "$next" ]]; then
    switch_image "$previous"
    ./crm-compose up -d --no-build backend frontend websocket </dev/null
  fi
  ping_crm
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
test "$(readlink "$active")" = "$previous"
switch_image "$next"
./crm-compose up -d --no-build backend frontend websocket </dev/null
ping_crm
if [[ "$mode" == initial ]]; then
  ./crm-compose exec -T backend bench --site "$site" execute rutv_crm_pipeline.zadarma_setup.apply </dev/null
fi
./crm-compose exec -T backend bench --site "$site" clear-cache </dev/null
./crm-compose exec -T backend env/bin/python - "$site" "$mode" <<'PY'
import os
import sys
import frappe

os.chdir("sites")
frappe.init(site=sys.argv[1])
frappe.connect()
try:
    from rutv_crm_pipeline.zadarma import CALL_LOG, DISPOSITION, EXTERNAL_ID, MISSED, PROVIDER_FIELD, phone_available, settings

    assert all(frappe.get_meta(CALL_LOG).has_field(field)
               for field in (DISPOSITION, EXTERNAL_ID, MISSED, PROVIDER_FIELD))
    assert frappe.db.exists("CRM View Settings", {"dt": CALL_LOG, "label": "Missed Zadarma Calls"})
    config = settings()
    if sys.argv[2] == "initial":
        assert not config.get("widget_enabled") and not config.get("logging_enabled")
    elif sys.argv[2] == "phone-ui":
        assert config.get("widget_enabled") and config.get("agents")
        user = next(iter(config.agents.values()))
        frappe.set_user(user)
        assert phone_available().get_json()["message"]["enabled"]
    elif sys.argv[2] == "address-ui":
        from uuid import uuid4
        from frappe.client import save
        from rutv_crm_pipeline.address_links import get_address_links

        frappe.set_user("Administrator")
        address = frappe.get_doc({
            "doctype": "Address", "address_title": f"RuTV address check {uuid4().hex}",
            "address_type": "Billing", "address_line1": "Original line",
            "city": "Tel Aviv", "country": "Israel",
        }).insert()
        try:
            before = get_address_links(selected=address.name)["selected"]
            assert before["can_write"] and "Original line" in before["label"]
            payload = address.as_dict()
            payload["address_line1"] = "Updated line"
            updated = save(payload)
            assert updated["name"] == address.name
            refreshed = get_address_links(selected=address.name)["selected"]
            assert "Updated line" in refreshed["label"] and "Original line" not in refreshed["label"]
        finally:
            frappe.db.rollback()
        assert not frappe.db.exists("Address", address.name)
        print("Existing Address saved under the same link and its label refreshed. Test data rolled back.")
    assert frappe.get_hooks("override_whitelisted_methods")["crm.integrations.api.get_recording_url"][-1].startswith(
        "rutv_crm_pipeline.zadarma."
    )
finally:
    frappe.destroy()
PY
request assets/crm/rutv-zadarma-v4.js | python3 -c 'import sys; assert "Zadarma browser phone" in sys.stdin.read()'
status=$(curl -sS -o /dev/null -w '%{http_code}' -H "Host: $site" \
  "http://127.0.0.1:8185/api/method/rutv_crm_pipeline.zadarma.webhook?zd_echo=disabled")
test "$status" = 403
start_flow
./crm-compose up -d --no-build queue-short queue-long scheduler </dev/null
publish nginx-crm.conf
trap - ERR
echo "CRM release is deployed."
