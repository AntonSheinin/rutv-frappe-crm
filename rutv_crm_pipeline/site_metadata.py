"""Install the versioned RuTV site definitions and keep existing records intact."""

import json
from collections import defaultdict
from pathlib import Path

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

from rutv_crm_pipeline import agreements, setup
from rutv_crm_pipeline.card_vault import ROLE as VAULT_ROLE


RESOURCES = Path(__file__).with_name("resources")


def insert_missing(doctype, values, identity=None):
    name = values.get("name")
    if not frappe.db.exists(doctype, identity or name):
        frappe.get_doc({**values, "doctype": doctype}).insert(set_name=name, ignore_permissions=True)


def execute():
    schema = json.loads((RESOURCES / "site-schema.json").read_text(encoding="utf-8"))
    native = json.loads((RESOURCES / "native-records.json").read_text(encoding="utf-8"))

    insert_missing("Role", {"role_name": VAULT_ROLE}, VAULT_ROLE)
    new_agreement_schema = not frappe.db.exists("DocType", agreements.AGREEMENT)
    for definition in schema["doctypes"]:
        insert_missing("DocType", definition)
    if new_agreement_schema:
        frappe.db.sql("INSERT IGNORE INTO tabSeries (name, current) VALUES (%s, 59999)", "RUTV-")

    fields = defaultdict(list)
    for definition in (*schema["fields"], *native["fields"]):
        fields[definition["dt"]].append({k: v for k, v in definition.items() if k not in {"doctype", "dt"}})
    create_custom_fields(fields, ignore_validate=True, update=False)

    for doctype, key in (("Property Setter", "property_setters"), ("CRM Deal Status", "deal_statuses"),
                         ("CRM Lead Status", "lead_statuses"), ("CRM Fields Layout", "layouts")):
        for definition in schema[key]:
            insert_missing(doctype, definition)
    for view in schema["public_views"]:
        identity = {key: view[key] for key in ("dt", "type", "label")}
        insert_missing("CRM View Settings", view, identity)

    form_scripts = (
        (setup.SCRIPT_NAME, setup.form_script()),
        (agreements.SCRIPT, (agreements.FILES / "agreement.js").read_text(encoding="utf-8")),
    )
    for name, script in form_scripts:
        insert_missing("CRM Form Script", {"name": name, "dt": setup.DEAL, "view": "Form", "enabled": 1, "script": script})
    if not frappe.db.exists("Email Template", agreements.EMAIL_TEMPLATE):
        agreements.configure_agreement_email()
    for flow in native["flows"]:
        insert_missing("Automation Flow", flow, {"title": flow["title"]})
