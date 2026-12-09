import frappe
from crm.api.doc import get_data
from crm.fcrm.doctype.crm_deal.api import get_deal_contacts as crm_deal_contacts
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

ADDRESS_PARTS = ("address_line1", "address_line2", "city")
ADDRESS_FIELDS = ["name", *ADDRESS_PARTS]
ADDITIONAL_ADDRESS_LINK = "custom_additional_address_link"
IDENTITY_DOCUMENT_FIELD = "custom_identity_document_number"


def configure_contact_additional_address():
    create_custom_fields({"Contact": [{
        "fieldname": ADDITIONAL_ADDRESS_LINK,
        "label": "Additional Address",
        "fieldtype": "Link",
        "options": "Address",
        "insert_after": "address",
    }]}, update=True)


def address_option(row):
    parts = [(row.get(field) or "").strip() for field in ADDRESS_PARTS]
    return {"value": row.name, "label": ", ".join(dict.fromkeys(part for part in parts if part))}


@frappe.whitelist()
def get_deal_contacts(name: str):
    contacts = crm_deal_contacts(name)
    if not contacts or not frappe.has_permission("Contact", "read"):
        return contacts

    names = sorted({contact["name"] for contact in contacts})
    links = frappe.get_list(
        "Contact", filters={"name": ["in", names]},
        fields=["name", "address", "phone", IDENTITY_DOCUMENT_FIELD], page_length=len(names),
    )
    by_contact = {link.name: link for link in links}
    for contact in contacts:
        link = by_contact.get(contact["name"])
        contact["phone"] = link.get("phone") if link else None
        if link and link.get(IDENTITY_DOCUMENT_FIELD):
            contact["identity_document_number"] = link[IDENTITY_DOCUMENT_FIELD]
    address_names = sorted({link.address for link in links if link.address})
    if not address_names or not frappe.has_permission("Address", "read"):
        return contacts

    rows = frappe.get_list("Address", filters={"name": ["in", address_names]}, fields=ADDRESS_FIELDS,
                           page_length=len(address_names))
    addresses = {row.name: row for row in rows}
    for contact in contacts:
        link = by_contact.get(contact["name"])
        if link and (address := addresses.get(link.address)):
            lines = ((address[field] or "").strip() for field in ADDRESS_PARTS[:2])
            contact["street_address"] = ", ".join(dict.fromkeys(filter(None, lines)))
            contact["address_city"] = (address.city or "").strip()
    return contacts


@frappe.whitelist()
def get_contact_list(**params):
    params["doctype"] = "Contact"
    result = frappe.call(get_data, **params)
    if result["view_type"] not in (None, "list", "group_by") or "address" not in result["rows"]:
        return result

    addresses = {row["address"] for row in result["data"] if row.get("address")}
    if not addresses or not frappe.has_permission("Address", "read"):
        return result

    rows = frappe.get_list(
        "Address", fields=ADDRESS_FIELDS, filters={"name": ["in", sorted(addresses)]}, page_length=len(addresses),
    )
    labels = {row.name: address_option(row)["label"] for row in rows}
    for contact in result["data"]:
        contact["address_label"] = labels.get(contact.get("address"))
    return result


@frappe.whitelist(methods=["POST"])
def get_address_links(txt: str = "", filters: str | dict | list | None = None, selected: str | None = None):
    if not frappe.has_permission("Address", "read"):
        return {"options": [], "selected": None}

    filters = frappe.parse_json(filters) or {}
    if isinstance(filters, dict):
        include_disabled = filters.pop("include_disabled", 0) == 1
        filters = [[key, *value] if isinstance(value, (list, tuple)) else [key, "=", value]
                   for key, value in filters.items()]
    else:
        include_disabled = 0
    if not include_disabled:
        filters.append(["disabled", "=", 0])

    text = txt.strip()
    search_fields = ["name", "address_title", *ADDRESS_PARTS, "state", "country"]
    rows = frappe.get_list(
        "Address",
        fields=ADDRESS_FIELDS,
        filters=filters,
        or_filters=[[field, "like", f"%{text}%"] for field in search_fields] if text else [],
        order_by="idx desc, modified desc, name asc",
        page_length=10,
    )
    options = [address_option(row) for row in rows]
    current = next((option for option in options if option["value"] == selected), None)
    if selected and not current:
        matches = frappe.get_list("Address", fields=ADDRESS_FIELDS, filters={"name": selected}, page_length=1)
        current = address_option(matches[0]) if matches else None
    if current:
        current = {
            **current,
            "can_write": bool(frappe.has_permission("Address", "write", doc=current["value"])),
        }
    return {"options": options, "selected": current}
