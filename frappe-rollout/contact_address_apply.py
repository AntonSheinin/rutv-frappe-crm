import os
import sys
from uuid import uuid4

import frappe


def verify_layout():
    from rutv_crm_pipeline.address_links import ADDITIONAL_ADDRESS_LINK
    from rutv_crm_pipeline.layouts import get_fields_layout, get_sidepanel_sections

    field = frappe.get_meta("Contact", cached=False).get_field(ADDITIONAL_ADDRESS_LINK)
    assert (field.label, field.fieldtype, field.options) == ("Additional Address", "Link", "Address")
    assert frappe.db.has_column("Contact", ADDITIONAL_ADDRESS_LINK)
    expected_fields = ["address", ADDITIONAL_ADDRESS_LINK]
    sections = get_fields_layout("Contact", "Data Fields")[0]["sections"]
    address_section = next(section for section in sections if section["name"] == "rutv_address")
    assert address_section["singleRow"]
    assert [[field["fieldname"] for field in column["fields"]] for column in address_section["columns"]] == [
        [fieldname] for fieldname in expected_fields
    ]
    sidebar_fields = get_sidepanel_sections("Contact")[0]["columns"][0]["fields"]
    primary = next(index for index, field in enumerate(sidebar_fields) if field["fieldname"] == "address")
    assert [field["fieldname"] for field in sidebar_fields[primary:primary + 2]] == expected_fields


def verify_address_updates():
    from frappe.client import set_value
    from rutv_crm_pipeline.address_links import ADDITIONAL_ADDRESS_LINK, get_address_links

    contact = frappe.get_list(
        "Contact",
        filters={"custom_additional_address": ["is", "set"], "address": ["is", "set"]},
        fields=["name", "address", "custom_additional_address"],
        page_length=1,
    )[0]
    address = frappe.get_doc({
        "doctype": "Address",
        "address_title": f"Address verification {uuid4().hex}",
        "address_type": "Billing",
        "address_line1": "First street",
        "city": "Haifa",
        "country": "Israel",
    }).insert()
    set_value("Contact", contact.name, ADDITIONAL_ADDRESS_LINK, address.name)
    saved = frappe.get_doc("Contact", contact.name)
    assert saved.get(ADDITIONAL_ADDRESS_LINK) == address.name
    assert saved.address == contact.address
    assert saved.custom_additional_address == contact.custom_additional_address
    address.address_line1 = "Second street"
    address.save()
    selected = get_address_links(selected=address.name)["selected"]
    assert selected["value"] == address.name and selected["label"] == "Second street, Haifa"
    assert selected["can_write"]


site, action = sys.argv[1:]
assert action in {"apply", "verify", "stage-test"}
if action == "stage-test":
    assert site == "contact-address-staging.local"

os.chdir("sites")
frappe.init(site=site)
frappe.connect()
frappe.set_user("Administrator")
try:
    if action == "apply":
        from rutv_crm_pipeline.address_links import configure_contact_additional_address

        configure_contact_additional_address()
    verify_layout()
    if action == "stage-test":
        verify_address_updates()
    if action == "apply":
        frappe.db.commit()
    print(f"Contact address {action} passed on {site}.")
finally:
    frappe.db.rollback()
    frappe.destroy()
