"""Schema required by CRM records from the completed legacy import."""

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields


RECORD = "RuTV Bitrix Import Record"


def field(name, label, kind="Data", **properties):
    return dict(fieldname=name, label=label, fieldtype=kind, read_only=1, no_copy=1, **properties)


def configure():
    if not frappe.db.exists("DocType", RECORD):
        frappe.get_doc({"doctype": "DocType", "name": RECORD, "module": "RuTV CRM", "custom": 1,
                        "permissions": [{"role": "System Manager", "read": 1}], "fields": [
                            field("source_kind", "Source Kind"), field("source_id", "Source ID"),
                            field("target_type", "Frappe Type", "Link", options="DocType"),
                            field("target_name", "Frappe Record", "Dynamic Link", options="target_type"),
                            field("batch_owner", "Batch Operator", "Link", options="User"),
                            field("source_snapshot", "Source Snapshot", "Long Text"),
                        ]}).insert()
    marker = field("custom_bitrix_imported", "Imported from Bitrix", "Check", hidden=1)
    create_custom_fields({
        "Address": [marker],
        "CRM Lead": [marker],
        "Contact": [marker],
        "CRM Deal": [marker,
                     field("custom_bitrix_open_without_end", "Imported Open Deal Without End Date", "Check", hidden=1),
                     field("custom_bitrix_balance_known", "Imported Opening Balance Available", "Check", hidden=1),
                     field("custom_bitrix_opening_balance", "Imported Opening Balance", "Currency", hidden=1),
                     field("custom_bitrix_opening_received", "Imported Payment Ledger Total", "Currency", hidden=1)],
        "CRM Task": [field("custom_bitrix_related_contact", "Related Contact", "Link", options="Contact")],
    }, update=True)
