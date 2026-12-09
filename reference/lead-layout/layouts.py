import frappe
from frappe import _
from crm.fcrm.doctype.crm_fields_layout.crm_fields_layout import (
    get_field_obj,
    get_fields_layout as crm_fields_layout,
    get_sidepanel_sections as crm_sidepanel_sections,
    handle_perm_level_restrictions,
)

from rutv_crm_pipeline.customer_fields import COMMISSIONS, CUSTOMER, PAYMENT_TERMS, groups
from rutv_crm_pipeline.lead_addresses import LEAD_ADDRESS_FIELD, LEGACY_ADDRESS_FIELDS
from rutv_crm_pipeline.pipeline import DEAL_TYPE_FIELD, PIPELINE_FIELD

CRM_TYPES = {"CRM Lead", "Contact", "CRM Deal"}
ORGANIZATION_FIELDS = {
    "organization", "organization_name", "organization_logo", "company_name", "company_description",
    "website", "industry", "no_of_employees", "annual_revenue", "linkedin", "twitter", "facebook",
    "job_title", "designation", "department", "territory",
}
PIPELINE_FIELDS = (PIPELINE_FIELD, DEAL_TYPE_FIELD)
LEAD_FIELDS = ("middle_name", "phone", "gender", "source", "lead_owner")
PERSON_MAIN_COLUMNS = {
    "CRM Lead": (("first_name", "mobile_no", "email"), ("last_name", "phone")),
    "Contact": (
        ("first_name", "mobile_no", "email_id", "custom_identity_document_number"),
        ("last_name", "phone"),
    ),
}
PERSON_ADDRESS_FIELDS = {
    "CRM Lead": (LEAD_ADDRESS_FIELD,),
    "Contact": ("address", "custom_additional_address"),
}
CONTACT_CREATE_REQUIRED = {"last_name", "mobile_no", "custom_identity_document_number"}
CONTACT_CREATE_HIDDEN = ("custom_original_contact_creation",)
DEAL_CREATE_FIELDS = ("deal_owner",)
DEAL_EDIT_FIELDS = ("lead_name", "lead", "deal_owner", "source", "deal_value", "currency",
                    "next_step", "probability", "expected_closure_date", "closed_date")
PAYMENT_METHODS = (
    ("Credit Card", ("custom_credit_card_payment", "custom_credit_card_installment_amount",
                     "custom_total_credit_card_payments", "custom_credit_card_installment_count")),
    ("Recurring Card", ("custom_recurring_card_payment", "custom_recurring_card_payment_amount",
                        "custom_total_recurring_card_payments", "custom_recurring_card_payment_count")),
    ("PayPal", ("custom_paypal_payment", "custom_paypal_payment_amount",
                "custom_total_paypal_payments", "custom_paypal_payment_count")),
    ("Cash", ("custom_cash_payment", "custom_cash_amount")),
)


def allowed(field):
    return (
        field and field.get("fieldname") not in ORGANIZATION_FIELDS
        and field.get("options") != "CRM Organization"
        and not field.get("hidden")
    )


def clean_sections(sections, exclude=()):
    for section in sections:
        if section.get("name") == "contacts_section" and not section.get("columns"):
            continue
        if section.get("name") == "organization_section":
            section["name"] = "rutv_deal_details" if section.get("label") else section["name"]
            if section.get("label"):
                section["label"] = _("Deal Details")
        for column in section.get("columns", []):
            column["fields"] = [
                field for field in column.get("fields", [])
                if isinstance(field, dict) and allowed(field) and field["fieldname"] not in exclude
            ]
        section["columns"] = [column for column in section.get("columns", []) if column["fields"]]
    return [section for section in sections if section.get("columns") or section.get("name") == "contacts_section"]


def existing_fields(sections):
    return {field["fieldname"] for section in sections for column in section.get("columns", [])
            for field in column["fields"]}


def additional_fields(doctype, names, present, *, include_tables=True, sidepanel=False):
    meta = frappe.get_meta(doctype)
    result = []
    for name in dict.fromkeys(names):
        if name in present:
            continue
        df = meta.get_field(name)
        field = df.as_dict() if df else None
        if not allowed(field) or (not include_tables and field["fieldtype"] in {"Table", "Table MultiSelect"}):
            continue
        handle_perm_level_restrictions(field, doctype)
        if field.get("hidden"):
            continue
        result.append(get_field_obj(field) if sidepanel else field)
    return result


def custom_fields(doctype):
    return [
        row.fieldname for row in frappe.get_all(
            "Custom Field", filters={"dt": doctype, "hidden": 0},
            fields=["fieldname", "fieldtype"], order_by="idx asc",
        )
        if row.fieldtype not in {"Section Break", "Column Break", "Tab Break", "HTML", "Button", "Heading"}
    ]


def section(name, label, fields):
    return {
        "name": name, "label": _(label), "opened": True,
        "columns": [{"name": name + "_fields", "fields": fields}],
    }


def person_section(doctype, name, label, columns):
    block = section(name, label, [])
    block["columns"] = [
        {"name": f"{name}_{index}", "fields": additional_fields(doctype, fields, set())}
        for index, fields in enumerate(columns)
    ]
    block["columns"] = [column for column in block["columns"] if column["fields"]]
    return block


def form_groups(doctype, split_payment_terms):
    for label, fieldnames in groups(doctype):
        if split_payment_terms and label == PAYMENT_TERMS:
            methods = {name for _, field_list in PAYMENT_METHODS for name in field_list}
            yield label, [name for name in fieldnames if name not in methods]
            yield from PAYMENT_METHODS
        else:
            yield label, fieldnames


def append_customer_sections(sections, doctype, names, present, *, sidepanel=False, split_payment_terms=False):
    grouped_names = set()
    for label, fieldnames in form_groups(doctype, split_payment_terms):
        grouped_names.update(fieldnames)
        fields = additional_fields(doctype, fieldnames, present, include_tables=not sidepanel, sidepanel=sidepanel)
        if not fields:
            if split_payment_terms and label == PAYMENT_TERMS:
                header = section("rutv_payment_terms", label, [])
                header.update(columns=[], headingOnly=True)
                sections.append(header)
            continue
        name = "rutv_" + label.lower().replace(" ", "_")
        new_section = section(name, label, fields)
        if not sidepanel:
            for field in fields:
                if field.get("read_only"):
                    field["show_empty_read_only"] = True
                    field["placeholder"] = _("Calculated on save")
        if not sidepanel and not any(field["fieldtype"] == "Table" for field in fields):
            new_section["columns"] = [
                {"name": f"{name}_{i}", "fields": fields[i::2]} for i in range(min(2, len(fields)))
            ]
        sections.append(new_section)
        present.update(field["fieldname"] for field in fields)

    other_names = (name for name in (*names, *custom_fields(doctype)) if name not in grouped_names)
    fields = additional_fields(doctype, other_names, present, include_tables=not sidepanel, sidepanel=sidepanel)
    if fields:
        sections.append(section("rutv_customer_fields", "Additional Details", fields))


@frappe.whitelist()
def get_fields_layout(doctype, type, parent_doctype=None):
    tabs = crm_fields_layout(doctype, type, parent_doctype)
    if doctype not in CRM_TYPES or type not in {"Quick Entry", "Required Fields", "Data Fields"}:
        return tabs

    initial = type in {"Quick Entry", "Required Fields"}
    initial_deal = doctype == "CRM Deal" and initial
    initial_person = doctype in PERSON_MAIN_COLUMNS and initial
    deal_create_hidden = ()
    if doctype == "CRM Deal":
        exclude = PIPELINE_FIELDS
        if initial_deal:
            grouped = dict(groups(doctype))
            deal_create_hidden = (
                "source", "currency", "next_step", *grouped.get(CUSTOMER, ()), *grouped.get(COMMISSIONS, ()),
            )
            exclude += ("status", "contact", "deal_value", "products", *deal_create_hidden, *grouped[PAYMENT_TERMS])
    elif initial_person:
        left, right = PERSON_MAIN_COLUMNS[doctype]
        exclude = (
            "salutation", "gender", "middle_name",
            *left, *right, *PERSON_ADDRESS_FIELDS[doctype],
        )
        if doctype == "CRM Lead":
            exclude += ("source", *LEGACY_ADDRESS_FIELDS)
        else:
            exclude += CONTACT_CREATE_HIDDEN
    else:
        exclude = ()
    for tab in tabs:
        sections = tab.get("sections", [])
        if initial_deal:
            sections = [s for s in sections if s.get("name") not in {"contact_section", "contact_details_section"}]
        tab["sections"] = clean_sections(sections, exclude)
    tabs = [tab for tab in tabs if tab["sections"]] or [{"name": "first_tab", "sections": []}]
    present = existing_fields([s for tab in tabs for s in tab["sections"]])

    if doctype == "CRM Deal":
        pipeline = additional_fields(doctype, PIPELINE_FIELDS, set())
        pipeline_section = section("rutv_pipeline", "Sales Pipeline", pipeline)
        if initial_deal:
            pipeline_section["columns"] = [
                {"name": field["fieldname"], "fields": [field]} for field in pipeline
            ]
        tabs[0]["sections"].insert(0, pipeline_section)
        names = DEAL_CREATE_FIELDS if initial_deal else DEAL_EDIT_FIELDS
        present.update(PIPELINE_FIELDS)
        if initial_deal:
            blocks = []
            contact = additional_fields(doctype, ("contact",), present)
            if contact:
                contact[0]["label"] = _("Related Contact")
                blocks.append(section("rutv_related_contact", "", contact))
            value = additional_fields(doctype, ("deal_value",), present)
            if value:
                value[0]["show_empty_read_only"] = True
                blocks.append(section("rutv_deal_value", "", value))
            products = additional_fields(doctype, ("products",), present)
            if products:
                blocks.append(section("rutv_deal_products", "Products", products))
            tabs[0]["sections"][1:1] = blocks
            present.update(existing_fields(blocks))
            present.update(deal_create_hidden)
    elif initial_person:
        person_sections = [
            person_section(
                doctype, "person_section", "Contact Details" if doctype == "Contact" else "Main Details",
                PERSON_MAIN_COLUMNS[doctype],
            ),
            person_section(doctype, "rutv_address", "", (PERSON_ADDRESS_FIELDS[doctype],)),
        ]
        tabs[0]["sections"][0:0] = [block for block in person_sections if block["columns"]]
        present.update(existing_fields(person_sections))
        if doctype == "CRM Lead":
            present.update(LEGACY_ADDRESS_FIELDS)
            names = ("lead_owner",)
        else:
            for column in person_sections[0]["columns"]:
                for field in column["fields"]:
                    if field["fieldname"] in CONTACT_CREATE_REQUIRED:
                        field["reqd"] = 1
            present.update(CONTACT_CREATE_HIDDEN)
            names = ()
    elif doctype == "CRM Lead":
        names = (*LEAD_FIELDS, "lead_temperature", "lead_score")
    else:
        names = ("middle_name",)

    append_customer_sections(
        tabs[0]["sections"], doctype, names, present, split_payment_terms=initial_deal,
    )
    if initial_deal:
        sections = tabs[0]["sections"]
        tabs[0]["sections"] = [block for block in sections if block["name"] != "rutv_appointments"]
        tabs[0]["sections"].extend(block for block in sections if block["name"] == "rutv_appointments")
    if initial_person and (doctype == "Contact" or type == "Quick Entry"):
        label = _("Lead Details") if doctype == "CRM Lead" else _("Additional Details")
        for block in tabs[0]["sections"]:
            if block["name"] == "rutv_customer_details":
                block["label"] = label
    return tabs


@frappe.whitelist()
def get_sidepanel_sections(doctype):
    sections = crm_sidepanel_sections(doctype)
    if doctype not in CRM_TYPES:
        return sections
    sections = clean_sections(sections)
    if doctype == "CRM Deal":
        names = (*PIPELINE_FIELDS, *DEAL_EDIT_FIELDS)
    elif doctype == "CRM Lead":
        names = (*LEAD_FIELDS, "lead_temperature", "lead_score")
    else:
        names = ("middle_name",)
    append_customer_sections(sections, doctype, names, existing_fields(sections), sidepanel=True)
    return sections
