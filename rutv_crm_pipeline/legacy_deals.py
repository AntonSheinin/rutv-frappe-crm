from decimal import Decimal
from zoneinfo import ZoneInfo
from datetime import datetime

import frappe
from frappe import _
from frappe.utils import cstr, getdate
from crm.fcrm.doctype.crm_deal.crm_deal import add_status_change_log

from rutv_crm_pipeline.customer_fields import (
    CREDIT_CARD_METHOD, INSTALLMENT_METHODS, PAYMENT_COMMENT_FIELDS, PAYMENT_TERMS_INPUTS,
    imported_credit_card_total,
)

OPEN_STAGES = {"New", "Meeting Scheduled", "On Trial", "Deal Draft", "Deal Agreed"}
ALLOWED = {"status", "custom_payments", *PAYMENT_TERMS_INPUTS,
           *(field["fieldname"] for field in PAYMENT_COMMENT_FIELDS.values())}
START_DATE = "custom_subscription_start_date"


def can_prepare_imported_agreement(deal):
    return bool(
        deal and deal.get("custom_bitrix_imported")
        and deal.status in {"New", "Deal Draft"}
        and not (deal.custom_contract_number or deal.custom_rutv_latest_agreement or deal.custom_rutv_inclusive_end)
    )


def editable(deal, today=None):
    if deal.custom_rutv_inclusive_end:
        today = today or datetime.now(ZoneInfo("Asia/Jerusalem")).date()
        return getdate(deal.custom_rutv_inclusive_end) >= today
    return deal.custom_bitrix_open_without_end


def payment_sum(rows):
    return sum((Decimal(str(row.amount or 0)) for row in rows), Decimal(0))


def row_values(rows):
    return [{key: value for key, value in row.get_valid_dict().items()
             if key not in {"name", "creation", "modified", "modified_by", "owner", "docstatus", "parent",
                            "parentfield", "parenttype", "idx"}} for row in rows]


def validate_changes(doc, before, allowed):
    for field in doc.meta.fields:
        name = field.fieldname
        if name in allowed or field.fieldtype in {"Section Break", "Column Break", "Tab Break", "HTML", "Button",
                                                 "Heading", "Fold", "Table MultiSelect"}:
            continue
        if field.fieldtype == "Table":
            changed = row_values(doc.get(name)) != row_values(before.get(name))
        elif field.fieldtype in {"Link", "Dynamic Link"}:
            changed = cstr(doc.get(name)) != cstr(before.get(name))
        else:
            changed = (doc.get(name) or None) != (before.get(name) or None)
        if changed:
            frappe.throw(_("{0} is fixed for imported records.").format(_(field.label or name)))


def protect_person(doc, method=None):
    before = doc.get_doc_before_save()
    if not before or not before.get("custom_bitrix_imported"):
        return
    if doc.doctype == "Address" and frappe.db.exists("Contact", {"address": doc.name}):
        if doc.has_value_changed("custom_bitrix_imported"):
            frappe.throw(_("The Bitrix import marker cannot be changed."))
        return
    allowed = {"converted"} if doc.doctype == "CRM Lead" else set()
    validate_changes(doc, before, allowed)
    if "converted" in allowed and before.converted and not doc.converted:
        frappe.throw(_("An imported lead cannot be unconverted."))


def prepare_legacy_deal(doc):
    before = doc.get_doc_before_save()
    if not before or not before.get("custom_bitrix_imported"):
        if doc.get("custom_bitrix_imported"):
            frappe.throw(_("Imported deals can only be created by the migration."))
        return False
    can_edit_payments = editable(before)
    allowed = ALLOWED if can_edit_payments else {"status"}
    if can_prepare_imported_agreement(before):
        allowed = allowed | {START_DATE}
    validate_changes(doc, before, allowed)
    if not can_edit_payments:
        return True
    prior_rows = {row.name: row.amount for row in before.custom_payments}
    if any(row.amount != prior_rows.get(row.name) and (row.amount is None or Decimal(str(row.amount)) < 0)
           for row in doc.custom_payments):
        frappe.throw(_("Enter a nonnegative amount on each new or changed payment."))
    for checked, amount, count, total in INSTALLMENT_METHODS:
        if not any(doc.has_value_changed(field) for field in (checked, amount, count)):
            continue
        if doc.get(checked) and not doc.get(count):
            doc.set(count, 1)
        if doc.get(checked) and (doc.get(count) < 1 or Decimal(str(doc.get(amount) or 0)) < 0):
            frappe.throw(_("Enter a nonnegative amount and at least one installment."))
        if checked == CREDIT_CARD_METHOD[0]:
            continue
        value = Decimal(str(doc.get(amount) or 0)) * doc.get(count) if doc.get(checked) else Decimal(0)
        doc.set(total, value)
    doc.set(CREDIT_CARD_METHOD[-1], imported_credit_card_total(doc))
    if not doc.custom_bitrix_balance_known:
        doc.custom_outstanding_balance = None
    else:
        doc.custom_outstanding_balance = Decimal(str(doc.custom_bitrix_opening_balance or 0)) - (
            payment_sum(doc.custom_payments) - Decimal(str(doc.custom_bitrix_opening_received or 0))
        )
    return True


class LegacyDealValidation:
    def validate(self):
        if not self.get("custom_bitrix_imported"):
            return super().validate()
        if self.has_value_changed("status"):
            add_status_change_log(self)

    def before_save(self):
        if not self.get("custom_bitrix_imported"):
            return super().before_save()

    def _validate_mandatory(self):
        if not self.get("custom_bitrix_imported"):
            return super()._validate_mandatory()


@frappe.whitelist()
def deal_policy(deal):
    doc = frappe.get_doc("CRM Deal", deal)
    doc.check_permission("read")
    imported = bool(doc.get("custom_bitrix_imported"))
    can_write = doc.has_permission("write")
    can_edit_payments = not imported or editable(doc)
    allowed = ALLOWED if can_edit_payments else {"status"}
    if can_prepare_imported_agreement(doc):
        allowed = allowed | {START_DATE}
    return {"imported": imported, "editable": bool(can_write and can_edit_payments),
            "can_change_status": bool(can_write),
            "balance_known": bool(not imported or doc.custom_bitrix_balance_known),
            "fields": sorted(allowed) if imported and can_write else []}
