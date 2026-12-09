"""Move single known recipients onto payments and preserve unmatched recipients in the import archive."""

import json
import os
import sys
from collections import defaultdict

import frappe

from rutv_crm_pipeline.bitrix_import import RECORD
from rutv_crm_pipeline.customer_fields import PAYMENT_ENTRY, PAYMENT_RECIPIENTS, configure_payment_entry_columns, retire_custom_field


DEAL = "CRM Deal"
LEGACY_TABLE = "RuTV Payment Recipient Entry"
LEGACY_FIELD = "custom_paid_to"
PAYMENTS_FILTER = {"parenttype": DEAL, "parentfield": "custom_payments"}
RECIPIENTS_FILTER = {"parenttype": DEAL, "parentfield": LEGACY_FIELD}


def migrate(apply):
    archived_rows = frappe.get_all(LEGACY_TABLE, filters=RECIPIENTS_FILTER, fields=["parent", "recipient"],
                                  order_by="parent asc, idx asc")
    recipients = defaultdict(list)
    for row in archived_rows:
        if row.recipient and row.recipient not in recipients[row.parent]:
            if row.recipient not in PAYMENT_RECIPIENTS:
                raise ValueError("A saved recipient is missing from the payment options")
            recipients[row.parent].append(row.recipient)

    parents = frappe.qb.DocType(DEAL)
    if recipients:
        (frappe.qb.from_(parents).select(parents.name).where(parents.name.isin(sorted(recipients)))
         .orderby(parents.name).for_update().run())

    def payment_rows():
        return frappe.get_all(PAYMENT_ENTRY, filters=PAYMENTS_FILTER, order_by="name asc",
                              fields=["name", "parent", "amount", "payment_date", "payment_type", "paid_to"])

    payment_with_recipient = set()
    updates = {}
    original = payment_rows()
    for payment in original:
        known = recipients.get(payment.parent, ())
        if len(known) == 1:
            payment_with_recipient.add(payment.parent)
            if not payment.paid_to:
                updates[payment.name] = {"paid_to": known[0]}

    unmatched = {name: names for name, names in recipients.items() if name not in payment_with_recipient}
    if unmatched:
        snapshots = frappe.get_all(RECORD, filters={"source_kind": "deal", "target_type": DEAL,
                                                   "target_name": ["in", sorted(unmatched)]},
                                   fields=["name", "target_name", "source_snapshot"])
        for record in snapshots:
            snapshot = json.loads(record.source_snapshot)
            snapshot["unmatched_payment_recipients"] = unmatched[record.target_name]
            frappe.db.set_value(RECORD, record.name, "source_snapshot", json.dumps(snapshot, ensure_ascii=False))
            assert json.loads(frappe.db.get_value(RECORD, record.name, "source_snapshot"))[
                "unmatched_payment_recipients"] == unmatched[record.target_name]

    if updates:
        frappe.db.bulk_update(PAYMENT_ENTRY, updates, update_modified=False)
    expected = [dict(row, **updates.get(row.name, {})) for row in original]
    if payment_rows() != expected:
        raise RuntimeError("Payment records changed outside the expected recipient backfill")
    if apply:
        retire_custom_field(DEAL, LEGACY_FIELD, require_empty=False)
        assert not frappe.get_meta(DEAL, cached=False).has_field(LEGACY_FIELD)
        assert frappe.db.count(LEGACY_TABLE, RECIPIENTS_FILTER) == len(archived_rows)
        frappe.db.commit()
        frappe.clear_cache(doctype=DEAL)
    else:
        frappe.db.rollback()
    return {"payment_rows_verified": len(original), "recipients_added_to_payments": len(updates),
            "deals_with_unmatched_recipients": len(unmatched),
            "deals_with_multiple_recipients": sum(len(names) > 1 for names in unmatched.values())}


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in {"configure", "check", "apply"}:
        raise SystemExit("Usage: migrate_payment_paid_to.py configure|check|apply")
    os.chdir("sites")
    frappe.init(site="crm.rutv.co.il")
    frappe.connect()
    frappe.set_user("Administrator")
    try:
        if sys.argv[1] == "configure":
            configure_payment_entry_columns()
            assert frappe.get_meta(PAYMENT_ENTRY, cached=False).get_field("paid_to").in_list_view
            frappe.db.commit()
        else:
            print(json.dumps(migrate(sys.argv[1] == "apply")))
    except Exception:
        frappe.db.rollback()
        raise
    finally:
        frappe.destroy()
