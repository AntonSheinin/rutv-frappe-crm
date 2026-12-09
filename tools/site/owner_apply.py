import os
import re
import sys

import frappe

TITLES = (
    "Trial result", "Disconnect trial", "Investigate and reschedule meeting",
    "Disconnect canceled service", "Disconnect ended service", "Follow up on declined trial",
    "Notify subscription calculation failure",
)
GUARD = re.compile(r" and doc\.deal_owner(?=[ )]|$)")
OWNER = "{{ doc.deal_owner or doc.owner or frappe.session.user }}"

os.chdir("sites")
frappe.init(site=sys.argv[1])
frappe.connect()
frappe.set_user("Administrator")

try:
    frappe.clear_cache()
    for title in TITLES:
        name = frappe.db.get_value("Automation Flow", {"title": "RuTV | " + title}, "name")
        if not name:
            continue
        flow = frappe.get_doc("Automation Flow", name)
        condition = GUARD.sub("", flow.condition)
        changed = flow.condition != condition
        flow.condition = condition
        for step in flow.actions:
            params = (step.params or "").replace("{{ doc.deal_owner }}", OWNER)
            guard = GUARD.sub("", step.step_condition or "")
            changed |= params != (step.params or "") or guard != (step.step_condition or "")
            step.params, step.step_condition = params, guard
        if changed:
            flow.save()
    frappe.clear_cache()
    frappe.db.commit()
except Exception:
    frappe.db.rollback()
    raise
finally:
    frappe.destroy()
