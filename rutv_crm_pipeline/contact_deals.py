import frappe
from frappe import _
from crm.api.doc import COUNT_NAME, get_data


DEAL = "CRM Deal"
DEFAULT_COLUMNS = (
    ("lead_name", "Deal Name", "Data", "18rem", None),
    ("deal_value", "Amount", "Currency", "9rem", None),
    ("status", "Status", "Link", "10rem", "CRM Deal Status"),
    ("email", "Email", "Data", "12rem", None),
    ("mobile_no", "Mobile Number", "Data", "11rem", None),
    ("deal_owner", "Deal Owner", "Link", "10rem", "User"),
    ("modified", "Last Modified", "Datetime", "8rem", None),
)


def contact_scope(contact):
    if not contact or not frappe.has_permission("Contact", "read", contact):
        frappe.throw(_("Not permitted"), frappe.PermissionError)
    return {"contacts.contact": contact}


@frappe.whitelist()
def count_contact_deals(contact: str):
    return frappe.get_list(DEAL, filters=contact_scope(contact), fields=[COUNT_NAME])[0].total_count


@frappe.whitelist()
def get_contact_deals(
    contact: str,
    filters: dict | None = None,
    columns: list | None = None,
    order_by: str = "modified desc",
    page_length: int = 20,
    page_length_count: int = 20,
):
    scope = contact_scope(contact)
    is_default = not columns
    if is_default:
        columns = [
            dict(key=key, label=_(label), type=fieldtype, width=width, options=options,
                 align="right" if fieldtype == "Currency" else "left")
            for key, label, fieldtype, width, options in DEFAULT_COLUMNS
        ]
    keys = [column["key"] for column in columns]
    rows = ["name", "currency", *keys]
    if "sla_status" in keys:
        rows.append("response_by")
    result = frappe.call(
        get_data,
        doctype=DEAL,
        filters=filters or {},
        default_filters=scope,
        order_by=order_by or "modified desc",
        page_length=page_length,
        page_length_count=page_length_count,
        columns=columns,
        rows=list(dict.fromkeys(rows)),
        view={"view_type": "list"},
    )
    result["is_default"] = is_default
    return result
