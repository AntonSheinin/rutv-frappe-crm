import os
import sys

import frappe

from rutv_crm_pipeline import agreements
from rutv_crm_pipeline.automation import SyncRenewalCallback

os.chdir("sites")
frappe.init(site=sys.argv[1])
frappe.connect()
frappe.set_user("Administrator")

try:
    frappe.clear_cache()
    agreements.configure_agreement_email()
    agreements.apply_form_action()
    flow = frappe.get_doc("Automation Flow", {"title": "RuTV | Sync renewal callback"})
    owner_trigger = 'doc.has_value_changed("deal_owner")'
    if owner_trigger not in flow.condition:
        flow.condition = flow.condition[:-1] + " or " + owner_trigger + ")"
        flow.save()

    for name in frappe.get_all("RuTV Agreement", pluck="name"):
        agreements.repair_existing_agreement(name)

    callback = SyncRenewalCallback()
    for name in frappe.get_all("CRM Deal", filters={"status": "Deal Finalized"}, pluck="name"):
        callback.execute(frappe.get_doc("CRM Deal", name), {}, {})
    frappe.clear_cache()
    frappe.db.commit()
except Exception:
    frappe.db.rollback()
    raise
finally:
    frappe.destroy()
