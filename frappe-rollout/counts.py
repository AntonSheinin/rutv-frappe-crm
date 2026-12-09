import json

import frappe

TRACKED_TYPES = (
    "CRM Deal", "CRM Lead", "Contact", "RuTV Agreement", "CRM Product", "CRM Task",
    "Communication", "Address", "File", "Email Queue",
)


def counts():
    return {
        "records": {dt: frappe.db.count(dt) for dt in TRACKED_TYPES},
        "agreement_series": frappe.db.get_value("Series", "RUTV-", "current", order_by=None),
    }


if __name__ == "__main__":
    import os
    import sys

    os.chdir("sites")
    frappe.init(site=sys.argv[1])
    frappe.connect()
    try:
        print(json.dumps(counts(), sort_keys=True))
    finally:
        frappe.destroy()
