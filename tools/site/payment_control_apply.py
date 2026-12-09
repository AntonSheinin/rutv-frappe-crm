import json
import os
import sys
from pathlib import Path

import frappe
from frappe.automation_engine.actions.base import get_action

from rutv_crm_pipeline import setup
from rutv_crm_pipeline.customer_fields import PAYMENT_TERMS_INPUTS


FLOW = "Automation Flow"
TITLE = "RuTV | Create Payment Control at finalization"
UPDATE_TITLE = "RuTV | Update Payment Control after payment plan changes"
ACTION = "RuTVCreatePaymentControl"
TRIGGERS = {
    TITLE: ("Field Value Changed", "status", "Deal Finalized", {}),
    UPDATE_TITLE: ("Doc Updated", "", "", {"update_existing_only": True}),
}


def verify():
    if not get_action(ACTION):
        raise RuntimeError("The Payment Control action is missing.")
    names = []
    for title, (trigger, field, value, params) in TRIGGERS.items():
        name = frappe.db.get_value(FLOW, {"title": title, "enabled": 1}, "name")
        if not name:
            raise RuntimeError(f"{title} is missing or disabled.")
        doc = frappe.get_doc(FLOW, name)
        if (
            (doc.document_type, doc.trigger_type, doc.trigger_field or "", doc.to_value or "", doc.run_as)
            != ("CRM Deal", trigger, field, value, "Automation User")
            or [step.action_type for step in doc.actions] != [ACTION]
            or json.loads(doc.actions[0].params) != params
        ):
            raise RuntimeError(f"Unexpected configuration for {title}.")
        if title == UPDATE_TITLE and any(
            f'doc.has_value_changed("{field}")' not in doc.condition for field in PAYMENT_TERMS_INPUTS
        ):
            raise RuntimeError("The update flow must watch all payment-plan inputs.")
        names.append(name)
    return ", ".join(names)


if __name__ == "__main__":
    site, command, filename = sys.argv[1:]
    definition = json.loads(Path(filename).read_text(encoding="utf-8"))
    os.chdir("sites")
    frappe.init(site=site)
    frappe.connect()
    frappe.set_user("Administrator")
    try:
        if command == "apply":
            frappe.clear_cache()
            for flow in definition["flows"]:
                if flow["title"] in TRIGGERS:
                    name = frappe.db.get_value(FLOW, {"title": flow["title"]}, "name")
                    setup.upsert(FLOW, name, dict(flow, enabled=1))
        elif command != "verify":
            raise ValueError(f"Unknown command {command}")
        name = verify()
        if command == "apply":
            frappe.db.commit()
        print(f"{command} succeeded for {site}: {name}")
    except Exception:
        frappe.db.rollback()
        raise
    finally:
        frappe.destroy()
