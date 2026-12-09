from collections import defaultdict
from decimal import Decimal

import frappe
from frappe.utils import nowdate


@frappe.whitelist(methods=["GET"])
def get_report():
    frappe.has_permission("CRM Deal", "read", throw=True)
    rows = frappe.get_list(
        "CRM Deal",
        filters={
            "status": "Deal Finalized",
            "custom_rutv_inclusive_end": [">=", nowdate()],
            "custom_outstanding_balance": [">", 0],
        },
        fields=["name", "lead_name", "currency", "custom_outstanding_balance"],
        order_by="custom_outstanding_balance desc, name asc",
        limit_page_length=0,
    )
    totals = defaultdict(Decimal)
    default_currency = frappe.db.get_single_value("FCRM Settings", "currency") or "ILS"
    for row in rows:
        row.currency = row.currency or default_currency
        totals[row.currency] += Decimal(str(row.custom_outstanding_balance))
    return {"deals": rows, "totals": [{"currency": currency, "amount": amount} for currency, amount in sorted(totals.items())]}
