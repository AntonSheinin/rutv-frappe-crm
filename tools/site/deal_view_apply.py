import json
import os
import sys

import frappe

from rutv_crm_pipeline.deal_views import add_deal_name_column

os.chdir("sites")
frappe.init(site=sys.argv[1])
frappe.connect()
frappe.set_user("Administrator")
try:
    filters = {"dt": "CRM Deal", "type": "list"}
    for view in frappe.get_all("CRM View Settings", filters=filters, fields=["name", "columns", "rows"]):
        columns = json.loads(view.columns or "[]")
        rows = json.loads(view.rows or "[]")
        if not columns and not rows:
            continue
        add_deal_name_column(columns, rows)
        frappe.db.set_value("CRM View Settings", view.name, {
            "columns": json.dumps(columns, ensure_ascii=False),
            "rows": json.dumps(rows, ensure_ascii=False),
        })
    frappe.db.commit()
    frappe.clear_cache()
finally:
    frappe.destroy()
