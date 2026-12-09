import re

import frappe
from frappe.model import get_permitted_fields
from frappe.query_builder.functions import Concat_ws
from pypika import Criterion, CustomFunction
from pypika.enums import Order
from pypika.terms import Case

from crm.api.command_palette import _parse_recent, _search_activity
from rutv_crm_pipeline.deal_views import DEAL_NAME_FIELD
from rutv_crm_pipeline.phone_matching import normalize


LEAD, CONTACT, DEAL = "CRM Lead", "Contact", "CRM Deal"
RECORDS = {
    LEAD: ("Lead", "lead_name", "first_name middle_name last_name organization email mobile_no phone status source"),
    CONTACT: ("Contact", "full_name", "first_name middle_name last_name company_name email_id mobile_no phone custom_additional_address"),
    DEAL: ("Deal", DEAL_NAME_FIELD, "organization organization_name first_name last_name email mobile_no phone status custom_contract_number custom_sales_pipeline custom_deal_type"),
}
ADDRESS_FIELDS = "name address_title address_line1 address_line2 city county state country pincode email_id phone"
LIMIT = 20
strip_phone_punctuation = CustomFunction("REGEXP_REPLACE", ["value", "pattern", "replacement"])


@frappe.whitelist(methods=["POST"])
def search(query: str = "", recent_names: str | None = None):
    query = (query or "").strip()[:160]
    if not query:
        return {"recent": recent_records(_parse_recent(recent_names))}
    terms = re.findall(r"[^\W_]+", query)
    if len(query) < 2 or not terms:
        return {}

    digits = phone_variants(query)
    addresses = None
    if frappe.has_permission("Address", "read"):
        address = frappe.qb.DocType("Address")
        fields = readable_fields("Address", ADDRESS_FIELDS.split())
        addresses = permitted_query("Address", ["name"]).where(
            matches(address, fields, terms, digits, ["phone"])
        )

    readable = {}
    for doctype, (_, title, fields) in RECORDS.items():
        if frappe.has_permission(doctype, "read"):
            readable[doctype] = readable_fields(doctype, ["name", title, *fields.split()])

    filters = {}
    results = []
    for doctype, fields in readable.items():
        table = frappe.qb.DocType(doctype)
        filters[doctype] = record_filter(doctype, table, fields, terms, digits, addresses, filters)
        results.extend(find_records(doctype, table, fields, filters[doctype], query, terms))

    try:
        activity = _search_activity(query)
    except frappe.PermissionError:
        activity = []
    return {"matches": results, "activity": activity}


def readable_fields(doctype, fields, parent=None):
    permitted = set(get_permitted_fields(doctype, parenttype=parent, permission_type="read"))
    return [field for field in dict.fromkeys(fields) if field in permitted]


def permitted_query(doctype, fields):
    return frappe.qb.get_query(doctype, fields=fields, ignore_permissions=False, order_by=None)


def phone_variants(query):
    if not re.fullmatch(r"[0-9+().\s-]+", query):
        return []
    digits = re.sub(r"\D", "", query)
    if len(digits) < 3:
        return []
    numbers = {digits}
    if normalized := normalize(query):
        numbers.add(normalized[1:])
        if normalized.startswith("+972"):
            numbers.add("0" + normalized[4:])
    return sorted(numbers)


def matches(table, fields, terms, numbers=(), phone_fields=()):
    text = Concat_ws(" ", *(table[field] for field in fields))
    text_match = Criterion.all(text.like(f"%{term}%") for term in terms)
    phones = [strip_phone_punctuation(table[field], "[^0-9]", "") for field in phone_fields if field in fields]
    return Criterion.any([text_match, *(phone.like(f"%{number}%") for phone in phones for number in numbers)])


def can_read_field(doctype, field):
    meta = frappe.get_meta(doctype)
    definition = meta.get_field(field)
    return bool(definition and definition.permlevel in meta.get_permlevel_access(permission_type="read"))


def child_parents(doctype, child, parentfield, condition):
    table = frappe.qb.DocType(child)
    return (
        frappe.qb.from_(table).select(table.parent)
        .where((table.parenttype == doctype) & (table.parentfield == parentfield) & condition)
    )


def record_filter(doctype, table, fields, terms, digits, addresses, other_filters):
    criteria = [matches(table, fields, terms, digits, ["mobile_no", "phone"])]
    if addresses is not None:
        address_field = {LEAD: "custom_address", CONTACT: "address"}.get(doctype)
        if address_field and can_read_field(doctype, address_field):
            criteria.append(table[address_field].isin(addresses))
        links = frappe.qb.DocType("Dynamic Link")
        linked_record = (
            frappe.qb.from_(links).select(links.link_name)
            .where((links.link_doctype == doctype) & (links.parenttype == "Address")
                   & (links.parentfield == "links") & links.parent.isin(addresses))
        )
        criteria.append(table.name.isin(linked_record))

    if doctype == CONTACT:
        for child, parentfield, field in (("Contact Phone", "phone_nos", "phone"), ("Contact Email", "email_ids", "email_id")):
            if can_read_field(doctype, parentfield) and readable_fields(child, [field], parent=doctype):
                condition = matches(frappe.qb.DocType(child), [field], terms, digits, ["phone"])
                criteria.append(table.name.isin(child_parents(doctype, child, parentfield, condition)))
        if (len(terms) == 1 and terms[0] in digits and len(terms[0]) >= 6
                and can_read_field(doctype, "custom_identity_document_number")):
            criteria.append(table.custom_identity_document_number == terms[0])

    if doctype == DEAL:
        if LEAD in other_filters and can_read_field(DEAL, "lead"):
            criteria.append(table.lead.isin(permitted_query(LEAD, ["name"]).where(other_filters[LEAD])))
        if CONTACT in other_filters:
            contacts = permitted_query(CONTACT, ["name"]).where(other_filters[CONTACT])
            if can_read_field(DEAL, "contact"):
                criteria.append(table.contact.isin(contacts))
            if can_read_field(DEAL, "contacts") and readable_fields("CRM Contacts", ["contact"], parent=DEAL):
                condition = frappe.qb.DocType("CRM Contacts").contact.isin(contacts)
                criteria.append(table.name.isin(child_parents(DEAL, "CRM Contacts", "contacts", condition)))
        product_fields = readable_fields("CRM Products", ["product_code", "product_name"], parent=DEAL)
        if product_fields and can_read_field(DEAL, "products"):
            condition = matches(frappe.qb.DocType("CRM Products"), product_fields, terms)
            criteria.append(table.name.isin(child_parents(DEAL, "CRM Products", "products", condition)))
    return Criterion.any(criteria)


def find_records(doctype, table, fields, criterion, query, terms):
    title_field = RECORDS[doctype][1]
    selected = readable_fields(doctype, title_fields(doctype))
    exact = table.name == query
    if "custom_contract_number" in fields:
        exact |= table.custom_contract_number == query
    rank = Case().when(exact, 3)
    if title_field in fields:
        title = table[title_field]
        rank = rank.when(title.like(f"{terms[0]}%"), 2).when(matches(table, [title_field], terms), 1)
    rows = (permitted_query(doctype, selected).where(criterion)
            .orderby(rank.else_(0), table.modified, order=Order.desc)
            .orderby(table.name).limit(LIMIT).run(as_dict=True))
    return present_records(doctype, rows)


def recent_records(recent):
    results = []
    for doctype, names in recent.items():
        if doctype not in RECORDS or not isinstance(names, list) or not frappe.has_permission(doctype, "read"):
            continue
        names = [name for name in names[:5] if isinstance(name, str)]
        if not names:
            continue
        fields = readable_fields(doctype, title_fields(doctype))
        rows = frappe.get_list(doctype, filters={"name": ["in", names]}, fields=fields, limit=len(names))
        by_name = {row.name: row for row in rows}
        results.extend(present_records(doctype, [by_name[name] for name in names if name in by_name]))
    return results


def title_fields(doctype):
    title = RECORDS[doctype][1]
    return (title, "organization", "name") if doctype == DEAL else (title, "name")


def present_records(doctype, rows):
    route = RECORDS[doctype][0]
    fields = title_fields(doctype)
    return [
        {"doctype": doctype, "name": row.name, "route": route,
         "title": next(row[field] for field in fields if row.get(field))}
        for row in rows
    ]
