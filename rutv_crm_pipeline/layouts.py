import frappe
from frappe import _
from crm.fcrm.doctype.crm_fields_layout.crm_fields_layout import (
    get_field_obj,
    get_fields_layout as crm_fields_layout,
    get_sidepanel_sections as crm_sidepanel_sections,
    handle_perm_level_restrictions,
)

from rutv_crm_pipeline.address_links import ADDITIONAL_ADDRESS_LINK
from rutv_crm_pipeline.customer_fields import (
    INSTALLMENT_METHODS, PAYMENT_COMMENT_FIELDS, PAYMENT_METHOD_NAMES, PAYMENT_TERMS_INPUTS,
)
from rutv_crm_pipeline.lead_addresses import LEAD_ADDRESS_FIELD

PERSON_LAYOUTS = {
    "CRM Lead": [
        ("person_section", "Main Details", ("first_name", "mobile_no", "email"), ("last_name", "phone")),
        ("rutv_address", "", (LEAD_ADDRESS_FIELD,)),
        ("rutv_lead_details", "Lead Details", ("source", "lead_owner"), ("status", "custom_repeat_inquiry")),
        ("rutv_appointments", "Appointments", ("custom_customer_appointments",)),
    ],
    "Contact": [
        ("person_section", "Contact Details", ("first_name", "mobile_no", "email_id"),
         ("last_name", "phone", "custom_identity_document_number")),
        ("rutv_address", "", ("address",), (ADDITIONAL_ADDRESS_LINK,)),
        ("rutv_contact_details", "Additional Details", ("custom_related_contact",)),
        ("rutv_appointments", "Appointments", ("custom_customer_appointments",)),
    ],
}
DEAL_SECTIONS = [
    ("rutv_pipeline", "Sales Pipeline", ("custom_sales_pipeline",), ("custom_deal_type",)),
    ("rutv_related_contact", "", ("contact",)),
    ("rutv_deal_value", "", ("deal_value",)),
    ("rutv_deal_products", "Products", ("products",)),
    ("rutv_subscription", "Subscription and Contract",
     ("custom_subscription_start_date", "custom_contract_comments"),
     ("custom_rutv_inclusive_end", "custom_contract_number")),
]
PAYMENT_COMMENT_NAMES = {field["fieldname"] for field in PAYMENT_COMMENT_FIELDS.values()}
PAYMENT_SECTIONS = [
    ("rutv_payment_terms", "Payment Terms"),
    *((f"rutv_payment_{index}", label,
       (enabled, total, PAYMENT_COMMENT_FIELDS[enabled]["fieldname"]), (amount, count))
      for index, (label, (enabled, amount, count, total)) in enumerate(zip(PAYMENT_METHOD_NAMES, INSTALLMENT_METHODS))),
]
DEAL_APPOINTMENTS = ("rutv_appointments", "Appointments", ("custom_meeting_at", "custom_deal_appointments"))
REQUIRED = {"Contact": {"last_name", "mobile_no", "custom_identity_document_number"}, "CRM Deal": {"contact"}}
CONTACT_CHANNEL_FIELDS = {"mobile_no", "phone", "email_id"}
CONTACT_DETAILS = ("first_name", "last_name", "mobile_no", "phone", "email_id", "custom_identity_document_number",
                   "address", ADDITIONAL_ADDRESS_LINK, "custom_related_contact")
LOCKED_DEAL = {"products", *PAYMENT_TERMS_INPUTS}
SIDEBAR_FIELDS = {
    "CRM Lead": {"first_name", "last_name", "email", "mobile_no", "phone", "status", "lead_owner",
                 "source", "custom_repeat_inquiry", LEAD_ADDRESS_FIELD},
    "Contact": set(CONTACT_DETAILS),
    "CRM Deal": {"deal_owner", "lead", "deal_value", "status", "custom_contract_number",
                 "custom_sales_pipeline", "custom_deal_type", "custom_outstanding_balance"},
}
LEAD_PERSON_FIELDS = ("phone", LEAD_ADDRESS_FIELD)


def build_section(meta, name, label, *columns, saved=False):
    section = {"name": name, "label": _(label), "opened": True, "columns": []}
    if not columns:
        section["headingOnly"] = True
    for index, names in enumerate(columns):
        fields = []
        for fieldname in names:
            df = meta.get_field(fieldname)
            if not df or df.hidden:
                continue
            field = df.as_dict()
            handle_perm_level_restrictions(field, meta.name)
            if field.get("hidden"):
                continue
            if fieldname in REQUIRED.get(meta.name, ()) and (meta.name != "Contact" or not saved):
                field["reqd"] = 1
            if saved and meta.name == "Contact" and fieldname in CONTACT_CHANNEL_FIELDS and not field.get("permlevel"):
                field["read_only"] = 0
            if fieldname == "contact" and meta.name == "CRM Deal":
                field["label"] = _("Related Contact")
            if saved and meta.name == "CRM Lead" and fieldname == "lead_owner":
                field["rutv_named_owner"] = True
            if meta.name == "CRM Deal" and fieldname in PAYMENT_COMMENT_NAMES:
                field["label"] = _("Comments")
                field["rows"] = 1
            if saved and meta.name == "CRM Deal" and fieldname in LOCKED_DEAL:
                field["read_only_depends_on"] = "eval:!doc.custom_rutv_renewal_source || doc.custom_rutv_latest_agreement"
            if saved and meta.name == "CRM Deal" and fieldname == "custom_subscription_start_date":
                field["read_only_depends_on"] = "eval:doc.custom_rutv_latest_agreement"
            if fieldname == "custom_rutv_renewal_source":
                field["depends_on"] = "eval:doc.custom_rutv_renewal_source"
            if field.get("read_only"):
                field["show_empty_read_only"] = True
                field["placeholder"] = _("Calculated on save") if not saved else ""
            if meta.name == "CRM Deal" and fieldname == "custom_rutv_inclusive_end":
                field["placeholder"] = _("Calculated at Deal Agreed")
            fields.append(field)
        if fields:
            section["columns"].append({"name": f"{name}_{index}", "fields": fields})
    return section


def definitions(doctype, saved):
    if doctype == "CRM Deal":
        blocks = list(DEAL_SECTIONS)
        if saved:
            blocks[2] = ("rutv_deal_value", "", ("deal_value",), ("custom_outstanding_balance",))
            del blocks[1]
            blocks[-1] = ("rutv_subscription", "Subscription and Contract",
                          ("custom_subscription_start_date", "custom_rutv_renewal_source"),
                          ("custom_rutv_inclusive_end", "custom_contract_number"))
            blocks.append(("rutv_agreement_comments", "", ("custom_contract_comments",)))
            blocks.extend(PAYMENT_SECTIONS)
            blocks.append(("rutv_payment_records", "Payment Records", ("custom_payments",)))
            blocks.append(DEAL_APPOINTMENTS)
            return blocks
        return blocks + PAYMENT_SECTIONS + [
            ("rutv_payment_records", "Payment Records", ("custom_payments", "custom_outstanding_balance")),
            ("rutv_deal_details", "Additional Details", ("deal_owner", "expected_closure_date")),
            DEAL_APPOINTMENTS,
        ]
    blocks = list(PERSON_LAYOUTS[doctype])
    if saved and doctype == "CRM Lead":
        blocks.insert(-1, ("rutv_related_records", "Related Records", ("custom_rutv_matched_contact", "custom_rutv_matched_lead")))
    return blocks


@frappe.whitelist()
def get_fields_layout(doctype, type, parent_doctype=None):
    if doctype not in SIDEBAR_FIELDS or type not in {"Quick Entry", "Required Fields", "Data Fields"}:
        return crm_fields_layout(doctype, type, parent_doctype)
    saved = type == "Data Fields"
    if saved:
        frappe.has_permission(doctype, "read", throw=True)
    else:
        frappe.has_permission(doctype, "create", throw=True)
    meta = frappe.get_meta(doctype)
    blocks = [build_section(meta, *item, saved=saved) for item in definitions(doctype, saved)]
    for block in blocks:
        if block["name"] == "rutv_agreement_comments":
            block["hideBorder"] = True
        if (doctype == "Contact" and block["name"] == "rutv_address") or (
            saved and doctype == "CRM Deal" and block["name"] == "rutv_deal_value"
        ):
            block["singleRow"] = True
    return [{"name": "first_tab", "sections": [b for b in blocks if b["columns"] or b.get("headingOnly")]}]


@frappe.whitelist()
def get_sidepanel_sections(doctype):
    if doctype == "Contact":
        frappe.has_permission(doctype, "read", throw=True)
        details = build_section(frappe.get_meta(doctype), "details_section", "Details", CONTACT_DETAILS, saved=True)
        for column in details["columns"]:
            column["fields"] = [get_field_obj(field) for field in column["fields"]]
        return [details] if details["columns"] else []
    sections = crm_sidepanel_sections(doctype)
    if doctype not in SIDEBAR_FIELDS:
        return sections
    kept = []
    seen = set()
    sidebar_fields = SIDEBAR_FIELDS[doctype]
    if doctype == "CRM Lead":
        sidebar_fields = sidebar_fields.difference(LEAD_PERSON_FIELDS)
    for section in sections:
        if section.get("name") == "contacts_section" and doctype == "CRM Deal":
            kept.append(section)
            continue
        for column in section.get("columns", []):
            column["fields"] = [field for field in column.get("fields", [])
                                if isinstance(field, dict) and field.get("fieldname") in sidebar_fields]
            seen.update(field["fieldname"] for field in column["fields"])
        section["columns"] = [column for column in section.get("columns", []) if column["fields"]]
        if section["columns"]:
            kept.append(section)
    meta = frappe.get_meta(doctype)
    if doctype == "CRM Lead":
        person_fields = build_section(meta, "person_section", "Person", LEAD_PERSON_FIELDS, saved=True)
        if person_fields["columns"]:
            column = person_fields["columns"][0]
            column["fields"] = [get_field_obj(field) for field in column["fields"]]
            person = next((section for section in kept if section["name"] == "person_section"), None)
            if person:
                person["columns"][-1]["fields"].extend(column["fields"])
            else:
                kept.append(person_fields)
    more = [name for name in sorted(sidebar_fields) if name not in seen]
    extra = build_section(meta, "rutv_additional", "Details", more, saved=True)
    for column in extra["columns"]:
        column["fields"] = [get_field_obj(field) for field in column["fields"]]
    return kept + ([extra] if extra["columns"] else [])
