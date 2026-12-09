import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

from .zadarma import CALL_LOG, DISPOSITION, EXTERNAL_ID, MISSED, PROVIDER_FIELD
from .setup import upsert


def apply():
    create_custom_fields({
        CALL_LOG: [
            {"fieldname": PROVIDER_FIELD, "fieldtype": "Data", "label": "Call Provider",
             "insert_after": "telephony_medium", "read_only": 1, "in_standard_filter": 1},
            {"fieldname": EXTERNAL_ID, "fieldtype": "Data", "label": "PBX Call ID",
             "insert_after": PROVIDER_FIELD, "read_only": 1, "hidden": 1},
            {"fieldname": DISPOSITION, "fieldtype": "Data", "label": "PBX Disposition",
             "insert_after": EXTERNAL_ID, "read_only": 1},
            {"fieldname": MISSED, "fieldtype": "Check", "label": "Confirmed Missed Call",
             "insert_after": DISPOSITION, "read_only": 1, "in_standard_filter": 1},
        ]
    })
    frappe.clear_cache(doctype=CALL_LOG)
    view = frappe.db.get_value("CRM View Settings", {
        "dt": CALL_LOG, "label": "Missed Zadarma Calls", "public": 1, "type": "list",
    })
    upsert("CRM View Settings", view, {
        "dt": CALL_LOG, "label": "Missed Zadarma Calls", "route_name": "Call Logs",
        "type": "list", "public": 1, "load_default_columns": 1,
        "filters": frappe.as_json({PROVIDER_FIELD: "Zadarma", MISSED: 1}),
        "order_by": "start_time desc",
    })
