import json
import os
import sys

import frappe

from rutv_crm_pipeline.customer_fields import retire_custom_field

DUPLICATE = "custom_subscription_end_date"
CANONICAL = "custom_rutv_inclusive_end"

os.chdir("sites")
frappe.init(site=sys.argv[1])
frappe.connect()
frappe.set_user("Administrator")

try:
    frappe.clear_cache()
    if frappe.get_meta("CRM Deal").has_field(DUPLICATE):
        mismatches = frappe.db.sql("""
            SELECT COUNT(*) FROM `tabCRM Deal`
            WHERE NOT (custom_subscription_end_date <=> custom_rutv_inclusive_end)
        """)[0][0]
        if mismatches:
            raise RuntimeError(f"Resolve the subscription end date on {mismatches} deal(s) before retiring the duplicate.")
        for view in frappe.get_all(
            "CRM View Settings", filters={"dt": "CRM Deal"},
            or_filters=[["columns", "like", f"%{DUPLICATE}%"], ["rows", "like", f"%{DUPLICATE}%"]],
            fields=["name", "columns", "rows"],
        ):
            columns = json.loads(view.columns or "[]")
            if any(column.get("key") == CANONICAL for column in columns):
                columns = [column for column in columns if column.get("key") != DUPLICATE]
            else:
                for column in columns:
                    if column.get("key") == DUPLICATE:
                        column.update(key=CANONICAL, label="Inclusive Subscription End")
            rows = json.loads(view.rows or "[]")
            if CANONICAL in rows:
                rows = [field for field in rows if field != DUPLICATE]
            else:
                rows = [CANONICAL if field == DUPLICATE else field for field in rows]
            frappe.db.set_value("CRM View Settings", view.name, {
                "columns": json.dumps(columns), "rows": json.dumps(rows),
            })
        retire_custom_field("CRM Deal", DUPLICATE, require_empty=False)
        frappe.clear_cache(doctype="CRM Deal")
    frappe.db.commit()
finally:
    frappe.destroy()
