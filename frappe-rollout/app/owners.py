import frappe

OWNER_FIELDS = {"CRM Lead": "lead_owner", "CRM Deal": "deal_owner"}


def responsible_owner(doc):
    field = OWNER_FIELDS.get(doc.doctype)
    return (doc.get(field) if field else None) or doc.owner or frappe.session.user


def default_entity_owner(doc, method=None):
    field = OWNER_FIELDS[doc.doctype]
    if doc.is_new() and not doc.get(field):
        doc.set(field, responsible_owner(doc))


def default_task_assignee(doc, method=None):
    if not doc.is_new() or doc.assigned_to:
        return
    source = doc.reference_doctype
    if doc.reference_docname and source in {*OWNER_FIELDS, "Contact"}:
        field = OWNER_FIELDS.get(source, "owner")
        relation = frappe.db.get_value(source, doc.reference_docname, [field, "owner"])
        if relation:
            doc.assigned_to = relation[0] or relation[1]
    doc.assigned_to = doc.assigned_to or doc.owner or frappe.session.user
