import frappe
from frappe import _

from rutv_crm_pipeline.customer_fields import calculate_deal_fields

PIPELINE_FIELD = "custom_sales_pipeline"
DEAL_TYPE_FIELD = "custom_deal_type"
AGREEMENT_STAGE = "Deal Agreed"

STAGES = {
    "New": ("Open", "blue", 0),
    "Meeting Scheduled": ("Ongoing", "green", 20),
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
        "New", "Meeting Scheduled", "Deal Draft", AGREEMENT_STAGE,
        "Deal Finalized", "No Deal Reached",
        "Meeting Did Not Take Place", "Deal Canceled", "Deal Ended", "Contract Renewed",
    ],
    "Phone Sales": [
        "New", "On Trial", "Deal Draft", AGREEMENT_STAGE,
        "Deal Finalized", "No Deal Reached",
        "Trial Declined", "Deal Canceled", "Deal Ended", "Contract Renewed",
    ],
}

DEAL_TYPES = ("New Sale", "Contract Renewal", "Add-on Sale")


def prepare_deal(doc, method=None):
    if doc.is_new() and not doc.status:
        doc.status = "New"
    calculate_deal_fields(doc)


def validate_deal(doc, method=None):
    pipeline = doc.get(PIPELINE_FIELD)
    if pipeline not in PIPELINES:
        frappe.throw(_("Select a sales pipeline."))
    if doc.get(DEAL_TYPE_FIELD) not in DEAL_TYPES:
        frappe.throw(_("Select a deal type."))
    if doc.is_new() and doc.status != "New":
        frappe.throw(_("New deals must start at New."))
    if doc.status not in PIPELINES[pipeline]:
        frappe.throw(_("Stage {0} does not belong to {1}.").format(doc.status, pipeline))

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
