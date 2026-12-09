import json
import os
import sys
from pathlib import Path

import frappe

from rutv_crm_pipeline import agreements, customer_fields, setup

REPLACED_FLOWS = (
    "Schedule in-person meeting", "Refresh meeting on stage entry", "Refresh meeting on date change",
    "Create subscription renewal callback", "Refresh renewal callback on stage entry",
    "Refresh renewal callback on end date", "Cancel ineligible renewal callback",
    "Cancel renewal callback after late link", "Cancel renewal callback after invalid end date",
    "Normalize and match new Lead", "Normalize and match changed Lead phone",
    "Normalize and match changed Lead mobile_no", "Index Contact phone numbers at creation",
    "Refresh Contact phone index",
)
SYNC_TITLES = {"RuTV | Sync scheduled meeting", "RuTV | Sync renewal callback"}


def update_flows(definitions):
    for flow in definitions["flows"]:
        if flow["title"] in SYNC_TITLES:
            existing = frappe.db.get_value("Automation Flow", {"title": flow["title"]}, "name")
            setup.upsert("Automation Flow", existing, dict(flow, enabled=1))
    for title in REPLACED_FLOWS:
        name = frappe.db.get_value("Automation Flow", {"title": "RuTV | " + title}, "name")
        if name:
            history = any(frappe.db.exists(dt, {"automation": name})
                          for dt in ("Automation Run", "Automation Trigger Queue"))
            if history:
                frappe.db.set_value("Automation Flow", name, {
                    "enabled": 0, "disabled_reason": "Superseded by RuTV automation consolidation.",
                })
            else:
                frappe.delete_doc("Automation Flow", name)


def retire_agreement_printing():
    for name in frappe.get_all("Property Setter", filters={
        "doc_type": agreements.AGREEMENT, "property": "default_print_format",
        "value": "RuTV Agreement PDF",
    }, pluck="name"):
        frappe.delete_doc("Property Setter", name)
    for name in ("RuTV Service Agreement", "RuTV Agreement PDF"):
        if frappe.db.exists("Print Format", name):
            frappe.delete_doc("Print Format", name)
    agreement = frappe.get_doc("DocType", agreements.AGREEMENT)
    fields = [field for field in agreement.fields if field.fieldname != "agreement_html"]
    if len(fields) != len(agreement.fields):
        agreement.set("fields", fields)
        agreement.save()
    for name in frappe.get_all("DocPerm", filters={"parent": agreements.AGREEMENT}, pluck="name"):
        frappe.db.set_value("DocPerm", name, "if_owner", 0)
    frappe.clear_cache(doctype=agreements.AGREEMENT)


def apply(site, definitions_path):
    definitions = json.loads(Path(definitions_path).read_text(encoding="utf-8"))
    os.chdir("sites")
    frappe.init(site=site)
    frappe.connect()
    frappe.set_user("Administrator")
    try:
        frappe.clear_cache()
        update_flows(definitions)
        retire_agreement_printing()
        for field in ("custom_rutv_finalized_agreement_number", "custom_rutv_date_inputs"):
            customer_fields.retire_custom_field("CRM Deal", field, require_empty=False)
        setup.upsert("CRM Form Script", setup.SCRIPT_NAME, {
            "dt": setup.DEAL, "view": "Form", "enabled": 1, "script": setup.form_script(),
        })
        frappe.clear_cache()
        frappe.db.commit()
    finally:
        frappe.destroy()


if __name__ == "__main__":
    apply(*sys.argv[1:])
