import re

import frappe
from frappe import _
from frappe.utils import add_days, add_months, cint, getdate, nowdate

from rutv_crm_pipeline.customer_fields import PAYMENT_TERMS_INPUTS, PRODUCT_TERM_FIELD, calculate_deal_fields
from rutv_crm_pipeline.legacy_deals import can_prepare_imported_agreement, prepare_legacy_deal

PIPELINE_FIELD = "custom_sales_pipeline"
DEAL_TYPE_FIELD = "custom_deal_type"
AGREEMENT_STAGE = "Deal Agreed"
RENEWED_STAGE = "Contract Renewed"
RENEWAL_SOURCE = "custom_rutv_renewal_source"
NAMED_TERM = re.compile(r"(?<!\w)([1-9][0-9]{0,2})\s*[-–]?\s*(?:months?|месяц(?:а|ев)?|мес|חודש(?:ים)?)(?!\w)", re.IGNORECASE)

STAGES = {
    "New": ("Open", "blue", 0),
    "On Trial": ("Ongoing", "green", 21),
    "Deal Draft": ("Ongoing", "green", 30),
    AGREEMENT_STAGE: ("Ongoing", "orange", 40),
    "Deal Finalized": ("Won", "green", 60),
    "No Deal Reached": ("Lost", "red", 70),
    "Meeting Did Not Take Place": ("Lost", "red", 80),
    "Trial Declined": ("Lost", "red", 81),
    "Deal Canceled": ("Lost", "red", 90),
    "Deal Ended": ("Lost", "gray", 100),
    "Contract Renewed": ("Won", "green", 110),
}

PIPELINES = {
    "In-Person Sales": [
        "New", "Deal Draft", AGREEMENT_STAGE,
        "Deal Finalized", "No Deal Reached",
        "Deal Canceled", "Deal Ended", "Contract Renewed",
    ],
    "Phone Sales": [
        "New", "On Trial", "Deal Draft", AGREEMENT_STAGE,
        "Deal Finalized", "No Deal Reached",
        "Trial Declined", "Deal Canceled", "Deal Ended", "Contract Renewed",
    ],
}

DEAL_TYPES = ("New Sale", "Contract Renewal", "Add-on Sale")


def prepare_deal(doc, method=None):
    agreeing = doc.status == AGREEMENT_STAGE and doc.has_value_changed("status")
    before = doc.get_doc_before_save()
    if prepare_legacy_deal(doc):
        if agreeing and can_prepare_imported_agreement(before):
            prepare_subscription_dates(doc, agreeing=True)
        return
    preparing_renewal = doc.get(RENEWAL_SOURCE) and not doc.custom_rutv_latest_agreement
    if doc.is_new():
        doc.status = doc.status or "New"
        doc.custom_sales_pipeline = doc.custom_sales_pipeline or "Phone Sales"
        doc.custom_deal_type = doc.custom_deal_type or "New Sale"
        doc.currency = doc.currency or "ILS"
        if preparing_renewal and not doc.flags.rutv_renewal_creation:
            frappe.throw(_("Create a renewal from the original deal."))
    else:
        if doc.has_value_changed(RENEWAL_SOURCE):
            frappe.throw(_("The original deal of a renewal cannot be changed."))
        term_locked = bool(before and before.custom_rutv_latest_agreement)
        if before and not preparing_renewal and (product_inputs(doc, term_locked) != product_inputs(before, term_locked)
                       or any(doc.get(field) != before.get(field) for field in PAYMENT_TERMS_INPUTS)):
            frappe.throw(_("Product lines and agreed payment terms are set when the deal is created."))
    if (doc.is_new() and not preparing_renewal) or (preparing_renewal and agreeing):
        validate_sale_details(doc)
    prepare_subscription_dates(doc, agreeing=agreeing)
    calculate_deal_fields(doc, validate_plan=not preparing_renewal or agreeing)


def validate_sale_details(doc):
    if not doc.products:
        frappe.throw(_("Add at least one product to the deal."))
    if any(not (row.product_name or "").strip() for row in doc.products):
        frappe.throw(_("Enter a Product Name for every product line."))
    if not any(row.contact and row.is_primary for row in doc.contacts):
        frappe.throw(_("Select a related Contact for the deal."))


def prepare_subscription_dates(doc, *, agreeing=False):
    if doc.custom_rutv_latest_agreement:
        if any(doc.has_value_changed(field) for field in ("custom_subscription_start_date", "custom_rutv_inclusive_end")):
            frappe.throw(_("Subscription dates are fixed once the agreement has been issued."))
        return

    if not agreeing:
        doc.custom_rutv_inclusive_end = None
        return

    if not doc.custom_subscription_start_date:
        frappe.throw(_("Enter the Subscription Start Date before moving this deal to Deal Agreed."))
    months = subscription_months(doc.products)
    if months < 1:
        frappe.throw(_("Enter Subscription Months on at least one product line before moving the deal to Deal Agreed."))

    start = getdate(doc.custom_subscription_start_date)
    doc.custom_rutv_inclusive_end = add_days(add_months(start, months), -1)
    if not doc.custom_rutv_business_close:
        doc.custom_rutv_business_close = start if doc.custom_sales_pipeline == "Phone Sales" else nowdate()


def subscription_months(products):
    codes = {row.product_code for row in products if row.product_code and not row.get(PRODUCT_TERM_FIELD)}
    catalog = {row.name: row.get(PRODUCT_TERM_FIELD) for row in frappe.get_all(
        "CRM Product", filters={"name": ["in", sorted(codes)]}, fields=["name", PRODUCT_TERM_FIELD],
    )} if codes else {}
    terms = []
    for row in products:
        term = cint(row.get(PRODUCT_TERM_FIELD) or catalog.get(row.product_code))
        if not term:
            matches = set(NAMED_TERM.findall(row.product_name or ""))
            if len(matches) == 1:
                term = cint(matches.pop())
        terms.append(term)
    return max(terms, default=0)


def product_inputs(doc, term_locked):
    fields = ("product_code", "product_name", "qty", "rate", "discount_percentage", "net_amount")
    if term_locked:
        fields += (PRODUCT_TERM_FIELD,)
    return [tuple(row.get(field) for field in fields) for row in doc.products]


def validate_deal(doc, method=None):
    pipeline = doc.get(PIPELINE_FIELD)
    if pipeline not in PIPELINES:
        frappe.throw(_("Select a sales pipeline."))
    if doc.get(DEAL_TYPE_FIELD) not in DEAL_TYPES:
        frappe.throw(_("Select a deal type."))
    if doc.is_new() and doc.status != "New":
        frappe.throw(_("New deals must start at New."))
    imported = doc.get("custom_bitrix_imported")
    if doc.status not in PIPELINES[pipeline] and (not imported or doc.has_value_changed("status")):
        frappe.throw(_("Stage {0} does not belong to {1}.").format(doc.status, pipeline))
    if doc.status == "Deal Finalized" and doc.has_value_changed("status"):
        if not imported and not doc.custom_rutv_latest_agreement:
            frappe.throw(_("Move the deal to Deal Agreed to issue its agreement before finalizing it."))
        if not doc.custom_rutv_inclusive_end:
            frappe.throw(_("A Subscription End Date is required before moving this deal to Deal Finalized."))
    if imported:
        return

    if not doc.lead_name and not doc.organization:
        contact = next((row.contact for row in doc.contacts if row.is_primary), None)
        if contact:
            doc.lead_name = frappe.get_cached_value("Contact", contact, "full_name")
        if not doc.lead_name:
            doc.lead_name = " ".join(filter(None, (doc.first_name, doc.last_name)))

    match STAGES[doc.status][0]:
        case "Won":
            doc.probability = 100
        case "Lost":
            doc.probability = 0
