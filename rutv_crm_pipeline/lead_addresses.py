import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

LEAD_ADDRESS_FIELD = "custom_address"


def configure_fields():
    create_custom_fields({
        "CRM Lead": [{
            "fieldname": LEAD_ADDRESS_FIELD,
            "label": "Address",
            "fieldtype": "Link",
            "options": "Address",
            "insert_after": "status",
        }],
    }, update=True)


def attach_to_contact(deal, method=None):
    """Carry the selected Address to a primary contact that has no address."""
    if not deal.lead or not frappe.has_permission("CRM Lead", "read", deal.lead):
        return
    address = frappe.db.get_value("CRM Lead", deal.lead, LEAD_ADDRESS_FIELD)
    if not address or not frappe.has_permission("Address", "read", address):
        return
    contact_name = deal.get("contact") or next(
        (row.contact for row in deal.get("contacts", []) if row.is_primary), None
    )
    if not contact_name:
        return

    contact = frappe.get_doc("Contact", contact_name, for_update=True)
    if not contact.get("custom_bitrix_imported") and not contact.address and contact.has_permission("write"):
        contact.db_set("address", address)
