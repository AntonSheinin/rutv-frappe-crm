import re

import frappe
from frappe.permissions import has_permission

KEYS = "custom_rutv_phone_keys"
LEAD = "CRM Lead"
CONTACT = "Contact"
CONTACT_MATCH = "custom_rutv_matched_contact"
LEAD_MATCH = "custom_rutv_matched_lead"
STATE = "custom_rutv_phone_match_state"


def normalize(raw):
    number = re.sub(r"[\s().-]", "", raw or "")
    if number.startswith("00"):
        number = "+" + number[2:]
    if re.fullmatch(r"972[0-9]+", number):
        number = "+" + number
    if number.startswith("+9720"):
        number = "+972" + number[5:]
    if re.fullmatch(r"0(?:[23489][0-9]{7}|[57][0-9]{8})", number):
        number = "+972" + number[1:]
    if number.startswith("+972"):
        return number if re.fullmatch(r"\+972(?:[23489][0-9]{7}|[57][0-9]{8})", number) else ""
    return number if re.fullmatch(r"\+[1-9][0-9]{7,14}", number) else ""


def index_phone_numbers(doc, method=None):
    values = [doc.mobile_no, doc.phone]
    if doc.doctype == CONTACT:
        values.extend(row.phone for row in doc.phone_nos)
    keys = sorted({key for value in values if (key := normalize(value))})
    doc.set(KEYS, "|" + "|".join(keys) + "|" if keys else "")


def keys_for(value):
    return set(filter(None, (value or "").split("|")))


def phone_filters(keys):
    return [[KEYS, "like", f"%|{key}|%"] for key in sorted(keys)]


def match_lead(lead, keys, excluding=None):
    if not keys:
        return None, None, "No Valid Number"

    def find(doctype):
        user = lead.lead_owner or lead.owner
        if not has_permission(doctype, "read", user=user, print_logs=False):
            return []
        excluded = {lead.name} if doctype == LEAD else set()
        if excluding and excluding.doctype == doctype:
            excluded.add(excluding.name)
        return frappe.get_list(
            doctype, filters={"name": ["not in", sorted(excluded)]} if excluded else None,
            or_filters=phone_filters(keys), user=user,
            pluck="name", limit_page_length=2,
        )

    contacts = find(CONTACT)
    if contacts:
        return (contacts[0], None, "Matched Contact") if len(contacts) == 1 else (
            None, None, "Multiple Contacts",
        )
    leads = find(LEAD)
    if leads:
        return (None, leads[0], "Matched Lead") if len(leads) == 1 else (
            None, None, "Multiple Leads",
        )
    return None, None, "No Match"


def refresh_phone_matches(doc, method=None):
    deleting = method == "on_trash"
    before = doc.get_doc_before_save()
    old = keys_for(before.get(KEYS)) if before else set()
    current = keys_for(doc.get(KEYS))
    key_changes = old != current
    refresh_self = doc.doctype == LEAD and not deleting and (
        key_changes or not before or doc.has_value_changed("lead_owner")
    )
    if not (key_changes or deleting or refresh_self):
        return

    names = set()
    affected = old | current
    if affected and (key_changes or deleting):
        names.update(frappe.get_all(LEAD, or_filters=phone_filters(affected), pluck="name"))
    if refresh_self:
        names.add(doc.name)
    if deleting and doc.doctype == LEAD:
        names.discard(doc.name)

    for name in sorted(names):
        lead = frappe.get_doc(LEAD, name, for_update=True)
        contact, other_lead, state = match_lead(lead, keys_for(lead.get(KEYS)), doc if deleting else None)
        values = {CONTACT_MATCH: contact, LEAD_MATCH: other_lead, STATE: state}
        if any((lead.get(field) or None) != value for field, value in values.items()):
            frappe.db.set_value(LEAD, name, values, update_modified=False)
        if doc.doctype == LEAD and doc.name == name:
            doc.update(values)
