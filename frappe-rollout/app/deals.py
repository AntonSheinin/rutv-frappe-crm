import frappe
import json

from frappe import _
from crm.automation.events import emit_lead_converted
from crm.fcrm.doctype.crm_deal.crm_deal import create_deal
from crm.fcrm.doctype.crm_lead.crm_lead import mark_converted
from frappe.utils import add_days
from rutv_crm_pipeline import card_vault
from rutv_crm_pipeline.legacy_records import RECORD
from rutv_crm_pipeline.customer_fields import PAYMENT_COMMENT_FIELDS, PAYMENT_TERMS_INPUTS
from rutv_crm_pipeline.owners import responsible_owner
from rutv_crm_pipeline.pipeline import PRODUCT_TERM_FIELD, RENEWAL_SOURCE, RENEWED_STAGE


RENEWAL_TERMS = (*PAYMENT_TERMS_INPUTS, *(field["fieldname"] for field in PAYMENT_COMMENT_FIELDS.values()))


def validate_contact(doc, method=None):
    if not doc.is_new():
        if doc.has_value_changed("custom_bitrix_imported"):
            frappe.throw(_("The Bitrix import marker cannot be changed."))
        return
    for field in ("last_name", "mobile_no", "custom_identity_document_number"):
        if not doc.get(field):
            frappe.throw(_("{0} is required.").format(doc.meta.get_label(field)))


def sync_primary_contact_fields(doc, method=None):
    if doc.is_new():
        return
    channels = (
        ("email_id", "email_ids", "email_id", "is_primary", None),
        ("mobile_no", "phone_nos", "phone", "is_primary_mobile_no", "is_primary_phone"),
        ("phone", "phone_nos", "phone", "is_primary_phone", "is_primary_mobile_no"),
    )
    for field, table, value_field, primary, shared_flag in channels:
        if not doc.has_value_changed(field):
            continue
        value = (doc.get(field) or "").strip()
        rows = doc.get(table)
        current = next((row for row in rows if row.get(primary)), None)
        selected = next((row for row in rows if value and row.get(value_field) == value), None)
        if current and current is not selected:
            shared = shared_flag and current.get(shared_flag)
            if not shared and not selected:
                if value:
                    current.set(value_field, value)
                    selected = current
                else:
                    doc.remove(current)
            else:
                current.set(primary, 0)
        if selected:
            selected.set(primary, 1)
        elif value:
            doc.append(table, {value_field: value, primary: 1})


def primary_contact(doc):
    return next((row.contact for row in doc.contacts if row.is_primary and row.contact), doc.contact)


def imported_person_snapshot(doc):
    if not doc.get("custom_bitrix_imported"):
        return {}
    kind = "lead" if doc.doctype == "CRM Lead" else "contact"
    snapshot = frappe.db.get_value(RECORD, {"source_kind": kind, "target_type": doc.doctype,
                                          "target_name": doc.name}, "source_snapshot")
    if not snapshot:
        frappe.throw(_("The imported record is missing its Bitrix import record."))
    return json.loads(snapshot)


@frappe.whitelist()
def lead_conversion_contact(lead: str):
    lead = frappe.get_doc("CRM Lead", lead)
    lead.check_permission("read")
    snapshot = imported_person_snapshot(lead)
    primary = next((source for source, flag, _ in snapshot.get("contact_links", ()) if flag == "Y"), None)
    if primary:
        contact = frappe.db.get_value(RECORD, {"source_kind": "contact", "target_type": "Contact", "source_id": primary}, "target_name")
        if contact and frappe.db.exists("Contact", contact) and frappe.has_permission("Contact", "read", contact):
            return contact
    return None


def renewal_source(name, *, lock=False):
    source = frappe.get_doc("CRM Deal", name, for_update=lock)
    source.check_permission("write")
    if source.status != RENEWED_STAGE:
        frappe.throw(_("Move the original deal to Contract Renewed first."))
    return source


def find_renewal(source):
    return frappe.db.get_value("CRM Deal", {RENEWAL_SOURCE: source}, "name")


@frappe.whitelist()
def renewal_defaults(deal):
    source = renewal_source(deal)
    if name := find_renewal(source.name):
        frappe.get_doc("CRM Deal", name).check_permission("read")
        return {"renewal_deal": name}
    return renewal_values(source)


def renewal_products(source):
    names = {row.product_name for row in source.products if row.product_name and not row.product_code}
    catalog = {}
    if names:
        for product in frappe.get_all("CRM Product", filters={"product_name": ["in", sorted(names)]},
                                      fields=["name", "product_name"]):
            catalog.setdefault(product.product_name.casefold(), []).append(product.name)
    products = []
    for row in source.products:
        matches = catalog.get((row.product_name or "").casefold(), [])
        products.append({
            "product_code": row.product_code or (matches[0] if len(matches) == 1 else None),
            "product_name": row.product_name or _("Imported product"),
            "qty": row.qty, "rate": row.rate or 0, "discount_percentage": row.discount_percentage,
            PRODUCT_TERM_FIELD: row.get(PRODUCT_TERM_FIELD),
        })
    return products


def renewal_values(source):
    end = source.custom_rutv_inclusive_end
    return {
        "contact": primary_contact(source),
        "custom_sales_pipeline": "Phone Sales",
        "custom_deal_type": "Contract Renewal",
        RENEWAL_SOURCE: source.name,
        "deal_owner": renewal_owner(source),
        "currency": source.currency or "ILS",
        "custom_subscription_start_date": str(add_days(end, 1)) if end else None,
        "products": renewal_products(source),
        **{field: source.get(field) for field in RENEWAL_TERMS},
    }


def renewal_owner(source):
    if source.custom_sales_pipeline == "In-Person Sales" and source.custom_rutv_renewal_owner:
        return source.custom_rutv_renewal_owner
    return responsible_owner(source)


def insert_renewal(source, overrides=None):
    values = renewal_values(source)
    if overrides:
        editable = {"contact", "deal_owner", "custom_subscription_start_date", "products",
                    "custom_payments", *RENEWAL_TERMS}
        values.update({key: value for key, value in overrides.items() if key in editable})
    contact = values["contact"]
    values["deal_owner"] = values["deal_owner"] or renewal_owner(source)
    if not contact:
        values["lead_name"] = source.lead_name or source.name
    same_contact = contact and contact == primary_contact(source)
    contacts = [contact] if contact else []
    if same_contact:
        contacts.extend(row.contact for row in source.contacts if row.contact and row.contact != contact)
    values["contacts"] = [
        {"contact": name, "is_primary": int(name == contact),
         **frappe.db.get_value("Contact", name, ["email_id as email", "mobile_no", "phone"], as_dict=True)}
        for name in dict.fromkeys(contacts)
    ]
    renewal = frappe.get_doc({"doctype": "CRM Deal", "status": "New", **values})
    renewal.flags.rutv_renewal_creation = True
    renewal.insert(ignore_permissions=True)
    if same_contact:
        card_vault.copy_for_renewal(source, renewal)
    return renewal.name


def create_on_renewed(doc, method=None):
    if doc.status == RENEWED_STAGE and doc.has_value_changed("status") and not find_renewal(doc.name):
        insert_renewal(doc)


@frappe.whitelist(methods=["POST"])
def create(doc: dict, lead=None):
    frappe.has_permission("CRM Deal", "create", throw=True)
    doc = dict(doc)
    source_name = doc.pop(RENEWAL_SOURCE, None)
    doc.pop("contacts", None)
    doc.pop("lead", None)
    contact = doc.get("contact")
    if not contact:
        frappe.throw(_("Select a related Contact in Create Deal."))
    customer = frappe.get_doc("Contact", contact)
    customer.check_permission("read")
    if imported_person_snapshot(customer).get("placeholder"):
        frappe.throw(_("Choose a customer contact for the new deal."))
    if source_name:
        source = renewal_source(source_name, lock=True)
        if existing := find_renewal(source_name):
            frappe.get_doc("CRM Deal", existing).check_permission("read")
            return existing
        return insert_renewal(source, doc)
    if lead:
        lead = frappe.get_doc("CRM Lead", lead, for_update=True)
        lead.check_permission("write")
        if imported_person_snapshot(lead).get("placeholder"):
            frappe.throw(_("An imported placeholder lead cannot be converted."))
        if lead.converted or frappe.db.exists("CRM Deal", {"lead": lead.name}):
            frappe.throw(_("This lead has already been converted."))
        if frappe.get_cached_value("CRM Lead Status", lead.status, "type") == "Lost":
            frappe.throw(_("Cannot convert a lead with status {0}.").format(lead.status))
        doc["lead"] = lead.name
        doc["deal_owner"] = doc.get("deal_owner") or responsible_owner(lead)
    name = create_deal(doc)
    if lead:
        if lead.get("custom_bitrix_imported"):
            lead.db_set("converted", 1)
        else:
            mark_converted(lead)
        emit_lead_converted(lead, name, contact, None)
    return name


@frappe.whitelist(methods=["POST"])
def convert(lead, deal: dict, existing_contact=None):
    deal = dict(deal)
    if existing_contact:
        deal["contact"] = existing_contact
    return create(deal, lead=lead)
