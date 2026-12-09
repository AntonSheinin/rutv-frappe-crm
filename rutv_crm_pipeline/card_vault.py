import base64
import binascii
import json
import os
import re
from pathlib import Path

import frappe
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from frappe import _
from frappe.utils import cint, flt, getdate, now

from rutv_crm_pipeline.legacy_deals import editable as legacy_payment_editable

ROLE = "RuTV Card Vault"
TABLE = "rutv_protected_card"
AUDIT = "rutv_card_audit"
KEY_DIR = Path(os.getenv("RUTV_CARD_KEY_DIR", "/run/rutv-card-vault"))
REVEAL_SECONDS = 20


def configure():
    private_key()
    cipher()
    frappe.db.sql_ddl(f"""
        CREATE TABLE IF NOT EXISTS `{TABLE}` (
            deal VARCHAR(140) PRIMARY KEY,
            ciphertext VARBINARY(128) NOT NULL,
            last_four CHAR(4) NOT NULL,
            expiry INT UNSIGNED NOT NULL,
            INDEX (expiry)
        ) ENGINE=InnoDB
    """)
    frappe.db.sql_ddl(f"""
        CREATE TABLE IF NOT EXISTS `{AUDIT}` (
            id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
            deal VARCHAR(140) NOT NULL,
            account VARCHAR(140) NOT NULL,
            action VARCHAR(24) NOT NULL,
            recorded_at DATETIME(6) NOT NULL,
            INDEX (deal, recorded_at)
        ) ENGINE=InnoDB
    """)
    if not frappe.db.exists("Role", ROLE):
        frappe.get_doc({"doctype": "Role", "role_name": ROLE}).insert()


def private_key():
    return serialization.load_pem_private_key((KEY_DIR / "capture.pem").read_bytes(), password=None)


def cipher():
    return AESGCM((KEY_DIR / "storage.key").read_bytes())


def user_allowed():
    return ROLE in frappe.get_roles()


def no_store():
    frappe.local.response_headers["Cache-Control"] = "no-store, private, max-age=0"
    frappe.local.response_headers["Pragma"] = "no-cache"


def permitted_deal(name, permission, *, lock=False):
    no_store()
    if not user_allowed():
        frappe.throw(_("Card vault access is required."), frappe.PermissionError)
    doc = frappe.get_doc("CRM Deal", name, for_update=lock)
    doc.check_permission(permission)
    return doc


def active_card_payments(deal):
    return bool(cint(deal.custom_credit_card_payment) and flt(deal.custom_outstanding_balance) > 0)


def current_imported_subscription(deal):
    return bool(deal.get("custom_bitrix_imported") and deal.custom_rutv_inclusive_end
                and getdate(deal.custom_rutv_inclusive_end) >= getdate())


def renewal_card_window(deal):
    is_open = deal.status in {"New", "On Trial", "Deal Draft", "Deal Agreed"}
    return bool(deal.get("custom_rutv_renewal_source") and (
        (is_open and not deal.custom_rutv_latest_agreement)
        or (deal.custom_rutv_inclusive_end and getdate(deal.custom_rutv_inclusive_end) >= getdate())
    ))


def card_available(deal):
    if renewal_card_window(deal):
        return True
    if deal.get("custom_bitrix_imported") and deal.custom_rutv_inclusive_end:
        return current_imported_subscription(deal)
    return active_card_payments(deal)


def card_reveal_available(deal, stored):
    return bool(stored and card_available(deal) and (
        stored.expiry >= current_month() or current_imported_subscription(deal) or renewal_card_window(deal)
    ))


def can_manage_card(deal):
    return not deal.get("custom_bitrix_imported") or legacy_payment_editable(deal)


def writable_card_deal(name):
    doc = permitted_deal(name, "write", lock=True)
    if not can_manage_card(doc):
        frappe.throw(_("The card on this historical deal is read-only."), frappe.PermissionError)
    return doc


def current_month():
    today = getdate()
    return today.year * 100 + today.month


def record(name, *, for_reveal=False, lock=False):
    fields = "last_four, expiry, ciphertext" if for_reveal else "last_four, expiry"
    rows = frappe.db.sql(f"SELECT {fields} FROM `{TABLE}` WHERE deal=%s" + (" FOR UPDATE" if lock else ""),
                         name, as_dict=True)
    return rows[0] if rows else None


def record_audit(name, action):
    frappe.db.sql(f"""
        INSERT INTO `{AUDIT}` (deal, account, action, recorded_at) VALUES (%s, %s, %s, %s)
    """, (name, frappe.session.user, action, now()))


def remove_record(name, action):
    frappe.db.sql(f"DELETE FROM `{TABLE}` WHERE deal=%s", name)
    if frappe.db._cursor.rowcount:
        record_audit(name, action)


def aad(name):
    return f"{frappe.local.site}:{name}".encode()


def valid_pan(number):
    if not isinstance(number, str) or not re.fullmatch(r"[0-9]{12,19}", number):
        return False
    total = 0
    for index, digit in enumerate(reversed(number)):
        value = int(digit) * (2 if index % 2 else 1)
        total += value - 9 if value > 9 else value
    return total % 10 == 0


def unpack_card(sealed, deal, *, allow_expired=False):
    if not isinstance(sealed, str) or len(sealed) > 1024:
        frappe.throw(_("Invalid card submission."))
    try:
        data = json.loads(private_key().decrypt(
            base64.b64decode(sealed, validate=True),
            padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=deal.encode()),
        ))
    except (ValueError, TypeError, binascii.Error, OSError):
        frappe.throw(_("Unable to open the card submission."))

    if not isinstance(data, dict) or set(data) != {"number", "expiry"} or not valid_pan(data["number"]):
        frappe.throw(_("Enter a valid card number."))
    expiry = data["expiry"]
    if not isinstance(expiry, str) or not re.fullmatch(r"20[0-9]{2}-(0[1-9]|1[0-2])", expiry):
        frappe.throw(_("Enter a valid expiry month and year."))
    month = int(expiry.replace("-", ""))
    if month < current_month() and not allow_expired:
        frappe.throw(_("The card has expired."))
    return data["number"], month


@frappe.whitelist(methods=["POST"])
def describe(deal):
    no_store()
    if not user_allowed():
        return {"allowed": False}
    doc = permitted_deal(deal, "read")
    stored = record(doc.name)
    can_manage = can_manage_card(doc) and doc.has_permission("write")
    active = active_card_payments(doc)
    return {
        "allowed": True, "can_store": active and can_manage,
        "can_remove": bool(stored and can_manage),
        "can_reveal": card_reveal_available(doc, stored),
        "last_four": stored.last_four if stored else None,
        "expiry": f"{stored.expiry % 100:02d}/{stored.expiry // 100 % 100:02d}" if stored else None,
        "expired": bool(stored and stored.expiry < current_month()),
    }


@frappe.whitelist(methods=["POST"])
def capture_key(deal):
    doc = writable_card_deal(deal)
    if not active_card_payments(doc):
        frappe.throw(_("This deal has no outstanding credit card payment."))
    return base64.b64encode(private_key().public_key().public_bytes(
        serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo,
    )).decode()


@frappe.whitelist(methods=["POST"])
def store_card(deal, sealed):
    doc = writable_card_deal(deal)
    if not active_card_payments(doc):
        frappe.throw(_("This deal has no outstanding credit card payment."))
    number, expiry = unpack_card(sealed, doc.name)
    save_protected_card(doc.name, number, expiry, "saved")


def save_protected_card(deal, number, expiry, action):
    nonce = os.urandom(12)
    protected = nonce + cipher().encrypt(nonce, number.encode(), aad(deal))
    frappe.db.sql(f"""
        INSERT INTO `{TABLE}` (deal, ciphertext, last_four, expiry)
        VALUES (%s, UNHEX(%s), %s, %s)
        ON DUPLICATE KEY UPDATE ciphertext=VALUES(ciphertext),
            last_four=VALUES(last_four), expiry=VALUES(expiry)
    """, (deal, protected.hex(), number[-4:], expiry))
    record_audit(deal, action)


def open_card(deal, stored):
    value = stored.ciphertext
    try:
        return cipher().decrypt(value[:12], value[12:], aad(deal)).decode()
    except (InvalidTag, ValueError, OSError):
        frappe.throw(_("The card record could not be opened."))


def copy_for_renewal(source, renewal):
    stored = record(source.name, for_reveal=True, lock=True)
    if stored:
        save_protected_card(renewal.name, open_card(source.name, stored), stored.expiry, "copied_on_renewal")


@frappe.whitelist(methods=["POST"])
def reveal_card(deal):
    doc = permitted_deal(deal, "read", lock=True)
    stored = record(doc.name, for_reveal=True)
    if not card_reveal_available(doc, stored):
        frappe.throw(_("No active card is available for this deal."))
    number = open_card(doc.name, stored)
    record_audit(doc.name, "revealed")
    return {"number": number, "seconds": REVEAL_SECONDS}


@frappe.whitelist(methods=["POST"])
def remove_card(deal):
    doc = writable_card_deal(deal)
    remove_record(doc.name, "removed")


def clear_card_on_settlement(doc, method=None):
    before = doc.get_doc_before_save()
    if before and doc.get("custom_rutv_renewal_source"):
        primary = lambda deal: next((row.contact for row in deal.contacts if row.is_primary), deal.contact)
        if primary(before) != primary(doc):
            remove_record(doc.name, "contact_changed")
            return
    if current_imported_subscription(doc) or renewal_card_window(doc):
        return
    if before and active_card_payments(before) and not active_card_payments(doc):
        remove_record(doc.name, "settled")


def clear_card_on_delete(doc, method=None):
    remove_record(doc.name, "deal_deleted")


def purge_expired_cards():
    # Retain expired cards on current subscriptions and renewals being prepared.
    join = f"""FROM `{TABLE}` AS card
        LEFT JOIN `tabCRM Deal` AS deal ON deal.name = card.deal
        WHERE card.expiry < %s AND NOT (
            (COALESCE(deal.custom_bitrix_imported, 0) = 1 OR COALESCE(deal.custom_rutv_renewal_source, '') != '')
            AND COALESCE(deal.custom_rutv_inclusive_end >= %s, 0)
        ) AND NOT (
            COALESCE(deal.custom_rutv_renewal_source, '') != ''
            AND COALESCE(deal.status, '') IN ('New', 'On Trial', 'Deal Draft', 'Deal Agreed')
            AND COALESCE(deal.custom_rutv_latest_agreement, '') = ''
        )"""
    cutoff = (current_month(), getdate())
    rows = frappe.db.sql(f"SELECT card.deal {join}", cutoff)
    for (name,) in rows:
        frappe.db.sql(f"DELETE card {join} AND card.deal=%s", (*cutoff, name))
        if frappe.db._cursor.rowcount:
            record_audit(name, "expired")
