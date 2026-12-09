import os
import sys

import frappe

from rutv_crm_pipeline.customer_fields import configure_payment_comments

os.chdir("sites")
frappe.init(site=sys.argv[1])
frappe.connect()
frappe.set_user("Administrator")
try:
    configure_payment_comments()
    frappe.db.commit()
    frappe.clear_cache(doctype="CRM Deal")
finally:
    frappe.destroy()
