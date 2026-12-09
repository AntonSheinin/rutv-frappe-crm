from collections import defaultdict

import frappe
from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.custom.doctype.property_setter.property_setter import make_property_setter
from frappe.utils import add_months, cint, flt, fmt_money

from rutv_crm_pipeline.lead_addresses import LEAD_ADDRESS_FIELD, configure_fields as configure_address_fields


APPOINTMENT_SERVICES = ("Installation", "Repair", "Demonstration")
PAYMENT_RECIPIENTS = (
    "Epica Media Group", "Media Market", "Dimlaz", "Getter", "Upay",
    "Central Installations (\u05d4\u05ea\u05e7\u05e0\u05d5\u05ea \u05d4\u05de\u05e8\u05db\u05d6)", "Other",
)

APPOINTMENT_COLUMNS = (
    {"fieldname": "starts_at", "label": "Start Date and Time", "fieldtype": "Datetime", "reqd": 1},
    {"fieldname": "ends_at", "label": "End Date and Time", "fieldtype": "Datetime"},
    {"fieldname": "service", "label": "Service", "fieldtype": "Select", "options": "\n" + "\n".join(APPOINTMENT_SERVICES)},
    {"fieldname": "staff_member", "label": "Staff Member", "fieldtype": "Link", "options": "User"},
)

CHILD_TABLES = {
    "RuTV Customer Appointment": APPOINTMENT_COLUMNS,
    "RuTV Deal Appointment": APPOINTMENT_COLUMNS,
    "RuTV Payment Entry": (
        {"fieldname": "amount", "label": "Amount", "fieldtype": "Currency", "reqd": 1,
         "options": "CRM Deal:parent:currency"},
    ),
    "RuTV Payment Recipient Entry": (
        {"fieldname": "recipient", "label": "Recipient", "fieldtype": "Select", "reqd": 1,
         "options": "\n" + "\n".join(PAYMENT_RECIPIENTS)},
    ),
}

CUSTOMER = "Customer Details"
APPOINTMENTS = "Appointments"
SUBSCRIPTION = "Subscription and Contract"
COMMISSIONS = "Commissions"
PAYMENT_TERMS = "Payment Terms"
PAYMENT_RECORDS = "Payment Records"


def field(bitrix_id, group, name, label, fieldtype, **properties):
    return (f"UF_CRM_{bitrix_id}", group, {
        "fieldname": f"custom_{name}", "label": label, "fieldtype": fieldtype, **properties,
    })


def currency(bitrix_id, group, name, label, **properties):
    return field(bitrix_id, group, name, label, "Currency", options="currency", **properties)


def appointments(bitrix_id, doctype, name):
    return field(bitrix_id, APPOINTMENTS, name, "Appointments", "Table", options=doctype)


FIELDS = {
    "CRM Lead": (
        appointments("1527490347900", "RuTV Customer Appointment", "customer_appointments"),
        field("1378628502", CUSTOMER, "original_lead_creation", "Original Lead Creation Date and Time", "Datetime"),
        field("1376771244", CUSTOMER, "repeat_inquiry", "Repeat Inquiry", "Check"),
    ),
    "Contact": (
        ("UF_CRM_1508166914285", CUSTOMER, {"fieldname": "address"}),
        field("1508167109968", CUSTOMER, "additional_address", "Additional Address", "Data"),
        appointments("5B0BDD32551B9", "RuTV Customer Appointment", "customer_appointments"),
        field("1548086830", CUSTOMER, "identity_document_number", "Identity Document Number", "Data"),
        field("1554636705", CUSTOMER, "related_contact", "Related Contact", "Link", options="Contact"),
        field("5C3B00552CA68", CUSTOMER, "original_contact_creation", "Original Contact Creation Date and Time", "Datetime"),
        field("5C3B005533EC0", CUSTOMER, "repeat_inquiry", "Repeat Inquiry", "Check", hidden=1),
    ),
    "CRM Deal": (
        field("1558342206", APPOINTMENTS, "meeting_at", "Meeting Date and Time", "Datetime"),
        field("1476304405", SUBSCRIPTION, "subscription_start_date", "Subscription Start Date", "Date"),
        field("1476304454", SUBSCRIPTION, "subscription_end_date", "Subscription End Date", "Date", read_only=1),
        field("1548849318", SUBSCRIPTION, "subscription_term_months", "Subscription Term (Months)", "Int", non_negative=1),
        field("1548747022", SUBSCRIPTION, "contract_number", "Contract Number", "Data", read_only=1, no_copy=1),
        field("1476308297", COMMISSIONS, "dealer_commission", "Dealer Commission", "Int"),
        field("1476304337", COMMISSIONS, "lead_handler_commission", "Lead Handler Commission", "Int"),
        field("1475142864", COMMISSIONS, "deal_commission", "Deal Commission", "Float", precision="2"),
        field("1548589598", PAYMENT_TERMS, "credit_card_payment", "Credit Card Payment", "Check"),
        field("1548589328", PAYMENT_TERMS, "credit_card_installment_count", "Credit Card Installment Count", "Int", non_negative=1),
        currency("1548589655", PAYMENT_TERMS, "credit_card_installment_amount", "Credit Card Installment Amount"),
        currency("1548611996", PAYMENT_TERMS, "total_credit_card_payments", "Total Credit Card Payments", read_only=1),
        field("1548589467", PAYMENT_TERMS, "recurring_card_payment", "Recurring Card Payment", "Check"),
        field("1548589545", PAYMENT_TERMS, "recurring_card_payment_count", "Recurring Card Payment Count", "Int", non_negative=1),
        currency("1548589710", PAYMENT_TERMS, "recurring_card_payment_amount", "Recurring Card Payment Amount"),
        currency("1548612081", PAYMENT_TERMS, "total_recurring_card_payments", "Total Recurring Card Payments", read_only=1),
        field("1548590031", PAYMENT_TERMS, "cash_payment", "Cash Payment", "Check"),
        currency("1548590063", PAYMENT_TERMS, "cash_amount", "Cash Amount"),
        field("1548592408", PAYMENT_TERMS, "paypal_payment", "PayPal Payment", "Check"),
        field("1548592438", PAYMENT_TERMS, "paypal_payment_count", "PayPal Payment Count", "Int", non_negative=1),
        currency("1548592471", PAYMENT_TERMS, "paypal_payment_amount", "PayPal Payment Amount"),
        currency("1548612345", PAYMENT_TERMS, "total_paypal_payments", "Total PayPal Payments", read_only=1),
        field("1552799995", PAYMENT_RECORDS, "payments", "Payments", "Table", options="RuTV Payment Entry"),
        currency("1553160323", PAYMENT_RECORDS, "outstanding_balance", "Outstanding Balance", read_only=1),
        field("1561884184", PAYMENT_RECORDS, "paid_to", "Paid To", "Table", options="RuTV Payment Recipient Entry"),
        appointments("1527490534508", "RuTV Deal Appointment", "deal_appointments"),
        field("5C472BE321076", CUSTOMER, "original_deal_creation", "Original Deal Creation Date and Time", "Datetime"),
        field("5C3B00550F0C2", CUSTOMER, "repeat_inquiry", "Repeat Inquiry", "Check"),
    ),
}


def groups(doctype):
    grouped = defaultdict(list)
    for _, group, definition in FIELDS[doctype]:
        grouped[group].append(definition["fieldname"])
    if doctype == "CRM Lead":
        grouped[CUSTOMER].insert(0, "source")
        grouped["Address"].append(LEAD_ADDRESS_FIELD)
    return grouped.items()


def apply():
    for doctype, columns in CHILD_TABLES.items():
        if not frappe.db.exists("DocType", doctype):
            frappe.get_doc({
                "doctype": "DocType",
                "name": doctype,
                "module": "RuTV CRM",
                "custom": 1,
                "istable": 1,
                "editable_grid": 1,
                "fields": [dict(column, in_list_view=1) for column in columns],
            }).insert()
        else:
            meta = frappe.get_meta(doctype)
            if not meta.istable or any(
                not (definition := meta.get_field(column["fieldname"]))
                or definition.fieldtype != column["fieldtype"]
                or (definition.options or "") != column.get("options", "")
                for column in columns
            ):
                frappe.throw(_("Existing child table {0} has an incompatible schema.").format(doctype))

    definitions = {}
    anchors = {"CRM Lead": "status", "Contact": "address", "CRM Deal": "custom_deal_type"}
    for doctype, fields in FIELDS.items():
        anchor = anchors[doctype]
        definitions[doctype] = []
        for _, _, definition in fields:
            if definition["fieldname"] == "address":
                existing = frappe.get_meta(doctype).get_field("address")
                if not existing or existing.options != "Address":
                    frappe.throw(_("The native Contact Address link is missing."))
                continue
            definitions[doctype].append(dict(definition, insert_after=anchor))
            anchor = definition["fieldname"]
    create_custom_fields(definitions, update=True)
    configure_address_fields()
    mark_deal_value_calculated()
    return {doctype: len(fields) for doctype, fields in FIELDS.items()}


def retire_contact_city():
    retire_custom_field("Contact", "custom_city")


def retire_obsolete_deal_fields():
    for fieldname in ("custom_city", "custom_document_folder_url"):
        retire_custom_field("CRM Deal", fieldname)


def retire_custom_field(doctype, fieldname, *, require_empty=True):
    field = frappe.db.exists("Custom Field", {"dt": doctype, "fieldname": fieldname})
    if not field:
        return
    if require_empty and frappe.db.exists(doctype, {fieldname: ["is", "set"]}):
        frappe.throw(_("{0} contains data. Preserve its values before removing it.").format(field))

    anchor = frappe.db.get_value("Custom Field", field, "insert_after")
    for dependent in frappe.get_all(
        "Custom Field", filters={"dt": doctype, "insert_after": fieldname}, pluck="name",
    ):
        frappe.db.set_value("Custom Field", dependent, "insert_after", anchor or "status")
    frappe.delete_doc("Custom Field", field)


def mark_deal_value_calculated():
    if not frappe.get_meta("CRM Deal").get_field("deal_value").read_only:
        make_property_setter("CRM Deal", "deal_value", "read_only", 1, "Check")


def configure_deal_totals():
    mark_deal_value_calculated()
    retire_custom_field("CRM Deal", "custom_total_amount_due", require_empty=False)


def calculate_product_totals(doc):
    for row in doc.products:
        row.amount = flt(flt(row.qty) * flt(row.rate), row.precision("amount"))
        row.discount_amount = flt(row.amount * flt(row.discount_percentage) / 100, row.precision("discount_amount"))
        row.net_amount = flt(row.amount - row.discount_amount, row.precision("net_amount"))
    doc.total = flt(sum(row.amount for row in doc.products), doc.precision("total"))
    doc.net_total = flt(sum(row.net_amount for row in doc.products), doc.precision("net_total"))
    doc.deal_value = flt(doc.net_total, doc.precision("deal_value"))


def calculate_deal_fields(doc):
    calculate_product_totals(doc)
    if not doc.meta.has_field("custom_subscription_term_months"):
        return

    start_date = doc.custom_subscription_start_date
    months = cint(doc.custom_subscription_term_months)
    doc.custom_subscription_end_date = add_months(start_date, months) if start_date and months > 0 else None

    doc.custom_total_credit_card_payments = flt(
        cint(doc.custom_credit_card_installment_count) * flt(doc.custom_credit_card_installment_amount),
        doc.precision("custom_total_credit_card_payments"),
    )
    doc.custom_total_recurring_card_payments = flt(
        cint(doc.custom_recurring_card_payment_count) * flt(doc.custom_recurring_card_payment_amount),
        doc.precision("custom_total_recurring_card_payments"),
    )
    doc.custom_total_paypal_payments = flt(
        cint(doc.custom_paypal_payment_count) * flt(doc.custom_paypal_payment_amount),
        doc.precision("custom_total_paypal_payments"),
    )
    precision = doc.precision("deal_value")
    payment_plan_total = flt(
        doc.custom_total_credit_card_payments + doc.custom_total_recurring_card_payments
        + flt(doc.custom_cash_amount) + doc.custom_total_paypal_payments,
        precision,
    )
    if payment_plan_total != doc.deal_value:
        payments = fmt_money(payment_plan_total, precision=precision, currency=doc.currency)
        products = fmt_money(doc.deal_value, precision=precision, currency=doc.currency)
        frappe.throw(_("Payment methods total {0}. They must add up to the Deal Value of {1}.").format(payments, products))

    doc.custom_outstanding_balance = flt(
        doc.deal_value - sum(flt(row.amount) for row in doc.custom_payments),
        doc.precision("custom_outstanding_balance"),
    )

    recipients = [row.recipient for row in doc.custom_paid_to]
    if len(recipients) != len(set(recipients)):
        frappe.throw(_("Select each payment recipient once."))


@frappe.whitelist(methods=["POST"])
def save_contact_appointments(contact, modified, rows):
    doc = frappe.get_doc("Contact", contact)
    doc.check_permission("write")
    if str(doc.modified) != modified:
        frappe.throw(_("This contact changed while you were editing it. Reopen Appointments and try again."),
                     frappe.TimestampMismatchError)
    original = {row.name: row for row in doc.get("custom_customer_appointments")}
    appointments = []
    for row in frappe.parse_json(rows):
        values = {column["fieldname"]: row.get(column["fieldname"]) for column in APPOINTMENT_COLUMNS}
        existing = original.pop(row.get("name"), None)
        if existing:
            existing.update(dict(values, idx=len(appointments) + 1))
            appointments.append(existing)
        else:
            appointments.append(values)
    doc.set("custom_customer_appointments", appointments)
    doc.save()
    return {"rows": doc.get("custom_customer_appointments"), "modified": doc.modified}
