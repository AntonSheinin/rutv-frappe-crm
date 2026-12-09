import re
from pathlib import Path

import frappe
from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.model.naming import getseries

from rutv_crm_pipeline.pipeline import AGREEMENT_STAGE
from rutv_crm_pipeline.setup import upsert

DEAL = "CRM Deal"
NUMBER_FIELD = "custom_contract_number"
PRINT_FORMAT = "RuTV Service Agreement"
SCRIPT = "RuTV Deal Agreement"
PREFIX = "RUTV-"
FIRST_NUMBER = 60_000
FILES = Path(__file__).with_name("agreement_files")


@frappe.whitelist(methods=["POST"])
def open_agreement(deal: str):
    """Issue once under a row lock, or return the number already saved on this deal."""
    doc = frappe.get_doc(DEAL, deal, for_update=True)
    doc.check_permission("read")
    doc.check_permission("print")
    number = doc.get(NUMBER_FIELD)
    if not number:
        doc.check_permission("write")
        if doc.status != AGREEMENT_STAGE:
            frappe.throw(_("Move the deal to Deal Agreed before creating its agreement."))
        number = PREFIX + getseries(PREFIX, 5)
        doc.db_set(NUMBER_FIELD, number, notify=True)
    return {"number": number, "format": PRINT_FORMAT}


def validate_agreement_number(doc, method=None):
    before = doc.get_doc_before_save()
    previous = before.get(NUMBER_FIELD) if before else None
    current = doc.get(NUMBER_FIELD)
    if current != previous and any(
        number and re.fullmatch(r"RUTV-[0-9]+", number, flags=re.IGNORECASE)
        for number in (current, previous)
    ):
        frappe.throw(_("Use the deal's agreement action to assign its agreement number."))


def seed_series():
    # Keep any pre-existing numbers and any higher counter value on redeploy.
    existing = frappe.db.sql(
        """SELECT MAX(CAST(SUBSTRING(custom_contract_number, 6) AS UNSIGNED))
           FROM `tabCRM Deal` WHERE custom_contract_number REGEXP %s""",
        (r"^RUTV-[0-9]+$",),
    )[0][0]
    frappe.db.sql(
        """INSERT INTO `tabSeries` (name, current) VALUES (%s, %s)
           ON DUPLICATE KEY UPDATE current = GREATEST(COALESCE(current, 0), VALUES(current))""",
        (PREFIX, max(FIRST_NUMBER - 1, existing or 0)),
    )


def apply():
    create_custom_fields({
        DEAL: [{
            "fieldname": "custom_contract_comments", "label": "Agreement Comments",
            "fieldtype": "Small Text", "insert_after": NUMBER_FIELD, "no_copy": 1,
        }],
    }, update=True)
    field = frappe.get_doc("Custom Field", {"dt": DEAL, "fieldname": NUMBER_FIELD})
    if not field.read_only or not field.no_copy:
        field.update({"read_only": 1, "no_copy": 1})
        field.save()
    seed_series()
    upsert("Print Format", PRINT_FORMAT, {
        "doc_type": DEAL,
        "print_format_for": "DocType",
        "module": "RuTV CRM",
        "standard": "No",
        "disabled": 0,
        "custom_format": 1,
        "print_format_type": "Jinja",
        "html": (FILES / "agreement.html").read_text(encoding="utf-8"),
    })
    apply_form_action()
    frappe.clear_cache(doctype=DEAL)
    return {"print_format": PRINT_FORMAT, "series": PREFIX}


def apply_form_action():
    upsert("CRM Form Script", SCRIPT, {
        "dt": DEAL, "view": "Form", "enabled": 1,
        "script": (FILES / "agreement.js").read_text(encoding="utf-8"),
    })
