import json
import os
import sys

import frappe

from rutv_crm_pipeline.customer_fields import retire_custom_field
from rutv_crm_pipeline.pipeline import PRODUCT_TERM_FIELD, prepare_subscription_dates

DEAL = "CRM Deal"
TERM_FIELD = "custom_subscription_term_months"

os.chdir("sites")
frappe.init(site=sys.argv[1])
frappe.connect()
frappe.set_user("Administrator")
try:
    # SB12 is the catalog's explicitly named 12-month subscription.
    product = frappe.db.get_value("CRM Product", "SB12", ["product_name", PRODUCT_TERM_FIELD], as_dict=True)
    if product and product.product_name == "Абонемент 12 месяцев" and not product.get(PRODUCT_TERM_FIELD):
        frappe.db.set_value("CRM Product", "SB12", PRODUCT_TERM_FIELD, 12)

    for view in frappe.get_all(
        "CRM View Settings", filters={"dt": DEAL},
        or_filters=[["columns", "like", f"%{TERM_FIELD}%"], ["rows", "like", f"%{TERM_FIELD}%"]],
        fields=["name", "columns", "rows"],
    ):
        columns = [col for col in json.loads(view.columns or "[]") if col["key"] != TERM_FIELD]
        rows = [field for field in json.loads(view.rows or "[]") if field != TERM_FIELD]
        frappe.db.set_value("CRM View Settings", view.name, {
            "columns": json.dumps(columns), "rows": json.dumps(rows),
        })
    for name in frappe.get_all(DEAL, filters={"custom_rutv_latest_agreement": ["is", "not set"]}, pluck="name"):
        deal = frappe.get_doc(DEAL, name, for_update=True)
        prepare_subscription_dates(deal)
        frappe.db.set_value(DEAL, name, "custom_rutv_inclusive_end", deal.custom_rutv_inclusive_end, update_modified=False)

    retire_custom_field(DEAL, TERM_FIELD, require_empty=False)
    frappe.db.commit()
    frappe.clear_cache()
finally:
    frappe.destroy()
