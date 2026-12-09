import base64
import hashlib
import hmac
import re
from datetime import datetime
from urllib.parse import urlencode
from zoneinfo import ZoneInfo


SIGNATURE_FIELDS = {
    "NOTIFY_START": ("caller_id", "called_did", "call_start"),
    "NOTIFY_INTERNAL": ("caller_id", "called_did", "call_start"),
    "NOTIFY_END": ("caller_id", "called_did", "call_start"),
    "NOTIFY_OUT_END": ("internal", "destination", "call_start"),
}
DISPOSITIONS = {
    "answered": "Completed", "busy": "Busy", "cancel": "Canceled",
    "no answer": "No Answer", "failed": "Failed", "call failed": "Failed",
    "no money": "Failed", "unallocated number": "Failed", "no limit": "Failed",
    "no day limit": "Failed", "line limit": "Failed", "no money, no limit": "Failed",
}
STATUS_RANK = {"Failed": 1, "Canceled": 2, "Busy": 3, "No Answer": 4, "Completed": 5}
PROVIDER_ID = re.compile(r"[A-Za-z0-9_.:-]{1,100}\Z")


def sign(secret, value):
    digest = hmac.new(secret.encode(), value.encode(), hashlib.sha1).hexdigest()
    return base64.b64encode(digest.encode()).decode()


def verify_event(payload, signature, secret):
    fields = SIGNATURE_FIELDS.get(payload.get("event"))
    return bool(fields and signature and signature.isascii() and hmac.compare_digest(
        signature, sign(secret, "".join(payload.get(field, "") for field in fields))
    ))


def api_headers(key, secret, path, parameters):
    query = urlencode(sorted(parameters.items()))
    checksum = hashlib.md5(query.encode(), usedforsecurity=False).hexdigest()
    return {"Authorization": key + ":" + sign(secret, path + query + checksum)}


def native_id(account, provider_id):
    identity = hashlib.sha256(f"{account}\0{provider_id}".encode()).hexdigest()
    return f"zadarma-{identity}"


def local_start(value, source_zone, target_zone):
    start = datetime.fromisoformat(value)
    if start.tzinfo is None:
        start = start.replace(tzinfo=ZoneInfo(source_zone))
    return start.astimezone(ZoneInfo(target_zone)).replace(tzinfo=None)
