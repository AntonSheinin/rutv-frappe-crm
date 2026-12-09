from datetime import datetime, timedelta, timezone
from html import escape
from ipaddress import ip_address, ip_network
from time import time
from urllib.parse import urlsplit

import frappe
import phonenumbers
import requests
from frappe.permissions import has_permission
from frappe.utils import get_system_timezone
from werkzeug.wrappers import Response

from .phone_matching import CONTACT, LEAD, phone_filters
from .zadarma_protocol import (
    DISPOSITIONS, PROVIDER_ID, SIGNATURE_FIELDS, STATUS_RANK, api_headers,
    local_start, native_id, verify_event,
)


CALL_LOG = "CRM Call Log"
DEAL = "CRM Deal"
PROVIDER = "Zadarma"
RECORDING_MARKER = "https://api.zadarma.com/v1/pbx/record/request/"
PROVIDER_FIELD = "custom_rutv_call_provider"
EXTERNAL_ID = "custom_rutv_pbx_call_id"
DISPOSITION = "custom_rutv_pbx_disposition"
MISSED = "custom_rutv_missed_call"
END_EVENTS = {"NOTIFY_END", "NOTIFY_OUT_END"}
API_BASE = "https://api.zadarma.com"
DEAL_DIAL_TTL = 24 * 60 * 60


def settings():
    return frappe._dict(frappe.conf.get("rutv_zadarma") or {})


def secret(config, name):
    return config.get(name) or ""


def call_api(config, path, **parameters):
    key = secret(config, "api_key")
    api_secret = secret(config, "api_secret")
    if not key or not api_secret:
        frappe.throw("Zadarma credentials are unavailable.")
    try:
        response = requests.get(
            API_BASE + path, params=sorted(parameters.items()),
            headers=api_headers(key, api_secret, path, parameters),
            timeout=(3, 8), allow_redirects=False,
        )
        response.raise_for_status()
        data = response.json()
    except (ValueError, requests.RequestException):
        frappe.throw("Zadarma API is unavailable.")
    if not response.ok or not isinstance(data, dict) or data.get("status") != "success":
        frappe.throw("Zadarma rejected the API request.")
    return data


def normalize(value, config, *, provider=False):
    value = str(value or "").strip()
    if provider and value.isascii() and value.isdigit() and not value.startswith("0"):
        value = "+" + value
    try:
        number = phonenumbers.parse(value, config.get("region") or "IL")
    except phonenumbers.NumberParseException:
        return ""
    if number.extension or not phonenumbers.is_valid_number(number):
        return ""
    return phonenumbers.format_number(number, phonenumbers.PhoneNumberFormat.E164)


def in_scope(payload, config):
    if payload["event"] == "NOTIFY_OUT_END":
        return payload.get("internal") in (config.get("agents") or {})
    did = normalize(payload.get("called_did"), config, provider=True)
    return bool(did and did in (config.get("inbound_dids") or []))


def configured_agent(config, extension):
    user = (config.get("agents") or {}).get(extension)
    return user if user and frappe.db.get_value("User", user, "enabled") else None


def reference_for(number, user):
    if not number or not user:
        return None
    filters = phone_filters({number})
    leads = frappe.get_all(LEAD, or_filters=filters, pluck="name", limit_page_length=2)
    contacts = frappe.get_all(CONTACT, or_filters=filters, pluck="name", limit_page_length=2)
    if len(leads) > 1 or len(contacts) > 1:
        return None
    deal_names = set()
    if leads:
        deal_names.update(frappe.get_all(DEAL, filters={"lead": leads[0]}, pluck="name", limit_page_length=2))
    if contacts:
        deal_names.update(frappe.get_all("CRM Contacts", filters={
            "parenttype": DEAL, "parentfield": "contacts", "contact": contacts[0],
        }, pluck="parent", limit_page_length=3))
    candidates = {(DEAL, name) for name in deal_names}
    for lead in leads:
        if not frappe.db.exists(DEAL, {"lead": lead}):
            candidates.add((LEAD, lead))
    if len(candidates) == 1:
        doctype, name = candidates.pop()
        if has_permission(doctype, "read", doc=name, user=user, print_logs=False):
            return doctype, name
    return None


def deal_dial_key(extension, number):
    return f"rutv-zadarma-deal-dial:{frappe.local.site}:{extension}:{number}"


def claim_deal_dial(extension, number, user, call_id, started_at):
    key = deal_dial_key(extension, number)
    with frappe.cache.lock(key + ":lock", timeout=10, blocking_timeout=3):
        attempts = frappe.cache.get_value(key, use_local_cache=False) or []
        matching = [
            attempt for attempt in attempts
            if attempt["user"] == user and -2 <= started_at - attempt["time"] <= 15
        ]
        attempt = next((item for item in matching if item.get("call") == call_id), None)
        if not attempt:
            pending = [item for item in matching if not item.get("call")]
            if len(pending) != 1:
                return None
            attempt = pending[0]
        if not has_permission(DEAL, "read", doc=attempt["deal"], user=user, print_logs=False):
            return None
        attempt["call"] = call_id
        frappe.cache.set_value(key, attempts, expires_in_sec=DEAL_DIAL_TTL)
        return DEAL, attempt["deal"]


def store_terminal(payload, config):
    if not config.get("logging_enabled") or not config.get("visibility_approved"):
        return "disabled"
    if not in_scope(payload, config):
        return "out_of_scope"
    provider_id = payload.get("pbx_call_id", "")
    if not PROVIDER_ID.fullmatch(provider_id):
        return "unresolved"
    disposition = payload.get("disposition", "").strip().lower()
    status = DISPOSITIONS.get(disposition)
    if not status:
        return "unresolved"
    try:
        start = local_start(payload.get("call_start", ""), config.provider_timezone, get_system_timezone())
        cutoff = local_start(config.cutover, get_system_timezone(), get_system_timezone())
        end = datetime.now().astimezone()
        latest = local_start(end.isoformat(), get_system_timezone(), get_system_timezone())
    except (TypeError, ValueError):
        return "unresolved"
    if start < cutoff or start > latest + timedelta(minutes=5):
        return "out_of_window"

    incoming = payload["event"] == "NOTIFY_END"
    extension = payload.get("internal")
    user = configured_agent(config, extension)
    if incoming and status == "Completed" and extension not in (
        set(config.get("agents") or {}) | set(config.get("fallback_extensions") or [])
    ):
        # The provider can mark a voicemail leg answered too.
        return "unresolved"
    source = normalize(payload.get("caller_id"), config, provider=True)
    destination = normalize(
        payload.get("called_did" if incoming else "destination"), config, provider=True,
    )
    raw_duration = payload.get("duration", "")
    duration = int(raw_duration) if raw_duration.isascii() and raw_duration.isdigit() and len(raw_duration) <= 6 else None
    if not destination and incoming:
        return "unresolved"
    # An unanswered extension leg alone cannot establish a missed customer call.
    missed = incoming and status != "Completed"
    if missed and destination not in (config.get("verified_single_leg_dids") or []):
        return "unresolved"

    call_id = native_id(config.account, provider_id)
    with frappe.cache.lock(f"rutv-zadarma:{frappe.local.site}:{call_id}", timeout=45, blocking_timeout=5):
        existing = frappe.db.get_value(CALL_LOG, {"id": call_id}, "name", for_update=True)
        doc = frappe.get_doc(CALL_LOG, existing, for_update=True) if existing else frappe.new_doc(CALL_LOG)
        if existing:
            if doc.type != ("Incoming" if incoming else "Outgoing"):
                return "unresolved"
            old_rank = STATUS_RANK.get(doc.status, 0)
            new_recording = bool(config.get("recording_roles") and payload.get("is_recorded") == "1"
                                 and not doc.recording_url)
            if old_rank > STATUS_RANK[status] or (not new_recording and
                old_rank == STATUS_RANK[status] and (doc.duration or 0) >= (duration or 0)
                and (doc.get("receiver" if incoming else "caller") or not user)
            ):
                return "duplicate"
        if not existing:
            doc.update({
                "id": call_id, "type": "Incoming" if incoming else "Outgoing",
                "from": source, "to": destination, "start_time": start,
                PROVIDER_FIELD: PROVIDER, EXTERNAL_ID: provider_id,
            })
            reference = None
            if not incoming and destination and user:
                started_at = local_start(payload["call_start"], config.provider_timezone, "UTC")
                reference = claim_deal_dial(
                    extension, destination, user, call_id, started_at.replace(tzinfo=timezone.utc).timestamp(),
                )
            reference = reference or reference_for(source if incoming else destination, user)
            if reference:
                doc.reference_doctype, doc.reference_docname = reference
        doc.update({"status": status, DISPOSITION: disposition, MISSED: int(missed)})
        if duration is not None:
            doc.duration = duration
        if user:
            doc.set("receiver" if incoming else "caller", user)
        if config.get("recording_roles") and payload.get("is_recorded") == "1":
            doc.recording_url = RECORDING_MARKER
        allow_unavailable_number(doc)
        doc.save(ignore_permissions=True)
        if doc.reference_doctype == DEAL and doc.reference_docname:
            frappe.publish_realtime(
                "docinfo_update",
                {"key": "call_logs", "doc": {"reference_doctype": DEAL, "reference_name": doc.reference_docname}},
                doctype=DEAL, docname=doc.reference_docname, after_commit=True,
            )
        frappe.db.commit()
    return "stored"


def source_allowed(config):
    ranges = config.get("source_networks") or ["185.45.152.40/30"]
    try:
        origin = ip_address(frappe.local.request_ip)
        return any(origin in ip_network(network) for network in ranges)
    except (TypeError, ValueError):
        return False


def allow_unavailable_number(doc, method=None):
    if (doc.get(PROVIDER_FIELD) == PROVIDER and (doc.id or "").startswith("zadarma-")
            and doc.type and doc.status and (not doc.get("from") or not doc.get("to"))):
        # Withheld numbers are empty. A placeholder would fail Frappe's phone validation.
        doc.flags.ignore_mandatory = True


@frappe.whitelist(allow_guest=True, methods=["GET", "POST"])
def webhook():
    config = settings()
    request = frappe.request
    if not config.get("logging_enabled") or not source_allowed(config):
        return Response(status=403)
    if request.method == "GET":
        echo = request.args.get("zd_echo", "")
        return Response(echo, mimetype="text/plain") if 0 < len(echo) <= 256 else Response(status=400)
    if request.mimetype != "application/x-www-form-urlencoded" or not request.content_length or request.content_length > 8192:
        return Response(status=400)
    if any(len(values) != 1 for _, values in request.form.lists()):
        return Response(status=400)
    payload = request.form.to_dict()
    event = payload.get("event")
    if event not in SIGNATURE_FIELDS:
        return Response(status=204)
    api_secret = secret(config, "api_secret")
    if not api_secret or not verify_event(payload, request.headers.get("Signature"), api_secret):
        return Response(status=403)
    if event in END_EVENTS:
        outcome = store_terminal(payload, config)
        if outcome == "unresolved":
            frappe.logger("rutv_zadarma").warning("Unresolved PBX call event: %s", event)
    return Response(status=204)


def user_extension(config):
    from crm.api import check_app_permission

    user = frappe.session.user
    if user == "Guest" or not config.get("widget_enabled") or not check_app_permission():
        return None
    extensions = [extension for extension, agent in (config.get("agents") or {}).items() if agent == user]
    if len(extensions) != 1 or not frappe.db.get_value("User", user, "enabled"):
        return None
    return extensions[0]


@frappe.whitelist(methods=["GET"])
def phone_available():
    return Response(
        frappe.as_json({"message": {"enabled": bool(user_extension(settings()))}}),
        mimetype="application/json", headers={"Cache-Control": "no-store"},
    )


@frappe.whitelist(methods=["POST"])
def register_deal_dial(deal: str, contact: str, number: str):
    config = settings()
    extension = user_extension(config)
    if not extension:
        frappe.throw("Zadarma is unavailable for this user.", frappe.PermissionError)
    if not config.get("logging_enabled") or not config.get("visibility_approved"):
        return
    frappe.has_permission(DEAL, "read", doc=deal, throw=True)
    frappe.has_permission(CONTACT, "read", doc=contact, throw=True)
    if not frappe.db.exists("CRM Contacts", {
        "parenttype": DEAL, "parentfield": "contacts", "parent": deal, "contact": contact,
    }):
        frappe.throw("The contact is not linked to this deal.", frappe.PermissionError)
    number = normalize(number, config)
    phones = frappe.get_list(CONTACT, filters={"name": contact}, fields=["mobile_no", "phone"], page_length=1)
    if not number or not phones or number not in {normalize(value, config) for value in phones[0].values()}:
        frappe.throw("The phone number is not available on this contact.", frappe.PermissionError)
    key = deal_dial_key(extension, number)
    with frappe.cache.lock(key + ":lock", timeout=10, blocking_timeout=3):
        now = time()
        attempts = frappe.cache.get_value(key, use_local_cache=False) or []
        attempts = [attempt for attempt in attempts if now - attempt["time"] < DEAL_DIAL_TTL]
        attempts.append({"time": now, "deal": deal, "user": frappe.session.user})
        frappe.cache.set_value(key, attempts, expires_in_sec=DEAL_DIAL_TTL)


@frappe.whitelist(methods=["GET"])
def phone_frame():
    if not user_extension(settings()):
        return Response(status=403)
    csrf_token = escape(frappe.sessions.get_csrf_token() or "", quote=True)
    return Response(
        '<!doctype html><html lang="en"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f'<meta name="csrf-token" content="{csrf_token}">'
        '<title>Zadarma phone</title>'
        '<style>#zdrmWPhI.zdrm-fixed.zdrm-webphone-left'
        '{left:50%;right:auto;transform:translateX(-50%)}</style>'
        '<body id="rutv-zadarma-frame" style="margin:0">'
        '<p id="rutv-zadarma-state" role="status">Connecting phone…</p>'
        '<script defer src="/assets/crm/rutv-zadarma-v4.js?v=deal-call-1"></script></body></html>',
        mimetype="text/html", headers={"Cache-Control": "no-store", "X-Frame-Options": "SAMEORIGIN"},
    )


@frappe.whitelist(methods=["POST"])
def widget_key():
    config = settings()
    extension = user_extension(config)
    if not extension:
        return Response(status=403)
    sip = (config.get("sip_logins") or {}).get(extension) or extension
    data = call_api(config, "/v1/webrtc/get_key/", sip=sip)
    key = data.get("key")
    if not isinstance(key, str) or not key:
        frappe.throw("Zadarma did not return a phone key.")
    return Response(
        frappe.as_json({"message": {"enabled": True, "key": key, "sip": sip}}),
        mimetype="application/json", headers={"Cache-Control": "no-store"},
    )


@frappe.whitelist(methods=["POST"])
def reconcile(start, end):
    frappe.only_for("System Manager")
    config = settings()
    if not config.get("logging_enabled") or not config.get("visibility_approved"):
        frappe.throw("Zadarma call logging is disabled.")
    start, end = datetime.fromisoformat(start), datetime.fromisoformat(end)
    if start.tzinfo or end.tzinfo or not timedelta(0) < end - start <= timedelta(days=1):
        frappe.throw("Supply a PBX-local window of up to 24 hours.")
    counts = {}
    for direction, event in (("in", "NOTIFY_END"), ("out", "NOTIFY_OUT_END")):
        result = call_api(config, "/v1/statistics/pbx/", call_type=direction, version=2,
                          start=start.strftime("%Y-%m-%d %H:%M:%S"),
                          end=end.strftime("%Y-%m-%d %H:%M:%S"), limit=1000)
        rows = result.get("stats") or []
        if len(rows) >= 1000:
            frappe.throw("Statistics window is too large. Use a shorter window.")
        for row in rows:
            payload = {
                "event": event, "call_start": row.get("callstart"),
                "pbx_call_id": row.get("pbx_call_id"), "caller_id": row.get("clid"),
                "internal": row.get("sip"), "duration": row.get("seconds"),
                "disposition": row.get("disposition"),
                "is_recorded": int(row.get("is_recorded") in (True, 1, "1", "true")),
                "called_did" if direction == "in" else "destination": row.get("destination"),
            }
            outcome = store_terminal({k: str(v) if v is not None else "" for k, v in payload.items()}, config)
            counts[outcome] = counts.get(outcome, 0) + 1
    return counts


@frappe.whitelist(methods=["GET"])
def get_recording_url(call_log_name):
    from crm.integrations.api import get_recording_url as native_recording

    if frappe.get_meta(CALL_LOG).has_field(PROVIDER_FIELD) and (
        frappe.db.get_value(CALL_LOG, call_log_name, PROVIDER_FIELD) == PROVIDER
    ):
        return recording(call_log_name)
    return native_recording(call_log_name)


@frappe.whitelist(methods=["GET"])
def recording(call_log, segment=0):
    config = settings()
    roles = set(config.get("recording_roles") or [])
    if not roles.intersection(frappe.get_roles()):
        frappe.throw("Recording playback is restricted.", frappe.PermissionError)
    log = frappe.get_doc(CALL_LOG, call_log)
    log.check_permission("read")
    if log.get(PROVIDER_FIELD) != PROVIDER or not log.get(EXTERNAL_ID):
        frappe.throw("Zadarma recording not available.", frappe.DoesNotExistError)
    if log.reference_doctype and log.reference_docname:
        frappe.get_doc(log.reference_doctype, log.reference_docname).check_permission("read")
    data = call_api(config, "/v1/pbx/record/request/", pbx_call_id=log.get(EXTERNAL_ID))
    urls = data.get("links") or ([data["link"]] if data.get("link") else [])
    index = int(segment)
    if not 0 <= index < len(urls):
        frappe.throw("Zadarma recording not available.", frappe.DoesNotExistError)
    url = urls[index]
    url_info = urlsplit(url)
    if url_info.scheme != "https" or url_info.netloc != "api.zadarma.com" or not url_info.path.startswith("/v1/pbx/record/download/"):
        frappe.throw("Unexpected Zadarma recording location.")
    forwarded = {}
    if range_header := frappe.request.headers.get("Range"):
        forwarded["Range"] = range_header
    try:
        upstream = requests.get(url, headers=forwarded, timeout=(3, 20), stream=True, allow_redirects=False)
    except requests.RequestException:
        return Response(status=502)
    if upstream.status_code not in (200, 206, 416):
        upstream.close()
        return Response(status=502)
    headers = {name: upstream.headers[name] for name in ("Accept-Ranges", "Content-Length", "Content-Range") if name in upstream.headers}
    headers.update({"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})
    response = Response(upstream.iter_content(65536), status=upstream.status_code, mimetype="audio/mpeg", headers=headers)
    response.call_on_close(upstream.close)
    return response
