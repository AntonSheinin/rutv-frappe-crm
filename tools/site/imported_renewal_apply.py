"""Enable existing status automations for imported deals without replaying old statuses."""

import json
import os
import re
import sys

import frappe

from rutv_crm_pipeline.agreements import apply_form_action


FLOW_TITLES = (
    "Trial result", "Disconnect trial", "Investigate and reschedule meeting", "Disconnect canceled service",
    "Disconnect ended service", "Follow up on declined trial", "Sync scheduled meeting", "Sync renewal callback",
)
CUTOFF = re.compile(r'\(doc\.creation and "%s" % doc\.creation >= "[0-9-]+ [0-9:]+"\)')


def include_imported(expression):
    if "doc.custom_bitrix_imported" in expression:
        return expression
    updated, count = CUTOFF.subn(lambda match: f"({match[0]} or doc.custom_bitrix_imported)", expression)
    if count != 1:
        raise RuntimeError("The automation's creation cutoff has changed")
    return updated


def run(apply):
    changed = 0
    for title in FLOW_TITLES:
        flow = frappe.get_doc("Automation Flow", {"title": f"RuTV | {title}", "document_type": "CRM Deal"})
        revised = include_imported(flow.condition)
        needs_update = flow.condition != revised
        flow.condition = revised
        for action in flow.actions:
            if action.step_condition:
                revised = include_imported(action.step_condition)
                needs_update = needs_update or action.step_condition != revised
                action.step_condition = revised
        if needs_update:
            changed += 1
            if apply:
                flow.save()
    if apply:
        apply_form_action()
        frappe.db.commit()
        frappe.clear_cache()
    return {"workflow_automations_checked": len(FLOW_TITLES), "workflow_automations_updated": changed}


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in {"check", "apply"}:
        raise SystemExit("Usage: imported_renewal_apply.py check|apply")
    os.chdir("sites")
    frappe.init(site="crm.rutv.co.il")
    frappe.connect()
    frappe.set_user("Administrator")
    try:
        print(json.dumps(run(sys.argv[1] == "apply")))
    except Exception:
        frappe.db.rollback()
        raise
    finally:
        frappe.destroy()
