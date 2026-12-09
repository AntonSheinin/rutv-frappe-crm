import os
import sys

import frappe
from frappe.core.doctype.scheduled_job_type.scheduled_job_type import insert_single_event

from rutv_crm_pipeline import card_vault

os.chdir("sites")
frappe.init(site=sys.argv[1])
frappe.connect()
frappe.set_user("Administrator")
try:
    frappe.clear_cache()
    card_vault.configure()
    insert_single_event("Hourly", "rutv_crm_pipeline.card_vault.purge_expired_cards")
    frappe.clear_cache()
    frappe.db.commit()
finally:
    frappe.destroy()
