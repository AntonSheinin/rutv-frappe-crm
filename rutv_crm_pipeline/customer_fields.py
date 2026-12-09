import frappe
from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.custom.doctype.property_setter.property_setter import make_property_setter
from frappe.utils import cint, flt, fmt_money

from rutv_crm_pipeline.lead_addresses import configure_fields as configure_address_fields


APPOINTMENT_SERVICES = ("Installation", "Repair", "Demonstration", "Payment Collection")
APPOINTMENT_SERVICE_OPTIONS = "\n" + "\n".join(APPOINTMENT_SERVICES)
APPOINTMENT_TYPES = ("RuTV Customer Appointment", "RuTV Deal Appointment")
CENTRAL_INSTALLATIONS = "Central Installations (\u05d4\u05ea\u05e7\u05e0\u05d5\u05ea \u05d4\u05de\u05e8\u05db\u05d6)"
PAYMENT_RECIPIENTS = (
    "Epica Media Group", "Media Market", "Dimlaz", "Getter", "Upay",
    CENTRAL_INSTALLATIONS, "Other",
)


def bitrix_payment_recipients(value):
    names = {recipient.casefold(): recipient for recipient in PAYMENT_RECIPIENTS}
    names.update({"התקנות המרכז": CENTRAL_INSTALLATIONS, "другое": "Other"})
    return list(dict.fromkeys(names[item.casefold()] for part in value.split(",") if (item := part.strip())))

APPOINTMENT_DURATION = {"fieldname": "appointment_duration", "label": "Duration", "fieldtype": "Duration"}
APPOINTMENT_COLUMNS = (
    {"fieldname": "starts_at", "label": "Start Date and Time", "fieldtype": "Datetime", "reqd": 1},
    APPOINTMENT_DURATION,
    {"fieldname": "service", "label": "Service", "fieldtype": "Select", "options": APPOINTMENT_SERVICE_OPTIONS},
    {"fieldname": "staff_member", "label": "Staff Member", "fieldtype": "Link", "options": "User"},
)

PAYMENT_DATE = {"fieldname": "payment_date", "label": "Payment Date", "fieldtype": "Date", "default": "Today"}
PAYMENT_METHOD_NAMES = ("Credit Card", "Recurring Card", "PayPal", "Cash")
PAYMENT_TYPE = {"fieldname": "payment_type", "label": "Payment Type", "fieldtype": "Select",
                "options": "\n" + "\n".join(PAYMENT_METHOD_NAMES)}
PAYMENT_PAID_TO = {"fieldname": "paid_to", "label": "Paid To", "fieldtype": "Select",
                   "options": "\n" + "\n".join(PAYMENT_RECIPIENTS)}
PAYMENT_ENTRY = "RuTV Payment Entry"
PRODUCT_TERM_FIELD = "custom_rutv_subscription_months"

CHILD_TABLES = {
    **{doctype: APPOINTMENT_COLUMNS for doctype in APPOINTMENT_TYPES},
    PAYMENT_ENTRY: (
        {"fieldname": "amount", "label": "Amount", "fieldtype": "Currency", "reqd": 1,
         "options": "CRM Deal:parent:currency"},
        PAYMENT_DATE,
        PAYMENT_TYPE,
        PAYMENT_PAID_TO,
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
        field("1376771244", CUSTOMER, "repeat_inquiry", "Repeat Inquiry", "Check"),
    ),
    "Contact": (
        ("UF_CRM_1508166914285", CUSTOMER, {"fieldname": "address"}),
        field("1508167109968", CUSTOMER, "additional_address", "Additional Address", "Data"),
        appointments("5B0BDD32551B9", "RuTV Customer Appointment", "customer_appointments"),
        field("1548086830", CUSTOMER, "identity_document_number", "Identity Document Number", "Data"),
        field("1554636705", CUSTOMER, "related_contact", "Related Contact", "Link", options="Contact"),
    ),
    "CRM Deal": (
        field("1558342206", APPOINTMENTS, "meeting_at", "Meeting Date and Time", "Datetime"),
        field("1476304405", SUBSCRIPTION, "subscription_start_date", "Subscription Start Date", "Date"),
        field("1548747022", SUBSCRIPTION, "contract_number", "Contract Number", "Data", read_only=1, no_copy=1),
        field("1476308297", COMMISSIONS, "dealer_commission", "Dealer Commission", "Int"),
        field("1476304337", COMMISSIONS, "lead_handler_commission", "Lead Handler Commission", "Int"),
        field("1475142864", COMMISSIONS, "deal_commission", "Deal Commission", "Float", precision="2"),
        field("1548589598", PAYMENT_TERMS, "credit_card_payment", "Credit Card Payment", "Check"),
        field("1548589328", PAYMENT_TERMS, "credit_card_installment_count", "Credit Card Installment Count", "Int", non_negative=1, default="1"),
        currency("1548589655", PAYMENT_TERMS, "credit_card_installment_amount", "Credit Card Installment Amount"),
        currency("1548611996", PAYMENT_TERMS, "total_credit_card_payments", "Total Credit Card Payments", read_only=1),
        field("1548589467", PAYMENT_TERMS, "recurring_card_payment", "Recurring Card Payment", "Check"),
        field("1548589545", PAYMENT_TERMS, "recurring_card_payment_count", "Recurring Card Payment Count", "Int", non_negative=1, default="1"),
        currency("1548589710", PAYMENT_TERMS, "recurring_card_payment_amount", "Recurring Card Payment Amount"),
        currency("1548612081", PAYMENT_TERMS, "total_recurring_card_payments", "Total Recurring Card Payments", read_only=1),
        field("1548590031", PAYMENT_TERMS, "cash_payment", "Cash Payment", "Check"),
        ("", PAYMENT_TERMS, {"fieldname": "custom_cash_installment_amount", "label": "Cash Installment Amount",
                              "fieldtype": "Currency", "options": "currency"}),
        ("", PAYMENT_TERMS, {"fieldname": "custom_cash_installment_count", "label": "Cash Installment Count",
                              "fieldtype": "Int", "default": "1", "non_negative": 1}),
        ("", PAYMENT_TERMS, {"fieldname": "custom_total_cash_payments", "label": "Total Cash Payments",
                              "fieldtype": "Currency", "options": "currency", "read_only": 1}),
        field("1548592408", PAYMENT_TERMS, "paypal_payment", "PayPal Payment", "Check"),
        field("1548592438", PAYMENT_TERMS, "paypal_payment_count", "PayPal Payment Count", "Int", non_negative=1, default="1"),
        currency("1548592471", PAYMENT_TERMS, "paypal_payment_amount", "PayPal Payment Amount"),
        currency("1548612345", PAYMENT_TERMS, "total_paypal_payments", "Total PayPal Payments", read_only=1),
        field("1552799995", PAYMENT_RECORDS, "payments", "Payments", "Table", options=PAYMENT_ENTRY),
        currency("1553160323", PAYMENT_RECORDS, "outstanding_balance", "Outstanding Balance", read_only=1),
        appointments("1527490534508", "RuTV Deal Appointment", "deal_appointments"),
        field("5C3B00550F0C2", CUSTOMER, "repeat_inquiry", "Repeat Inquiry", "Check"),
    ),
}


def configure_payment_entry_columns():
    if not frappe.db.exists("DocType", PAYMENT_ENTRY):
        return
    doctype = frappe.get_doc("DocType", PAYMENT_ENTRY)
    existing = {field.fieldname for field in doctype.fields}
    missing = [column for column in (PAYMENT_DATE, PAYMENT_TYPE, PAYMENT_PAID_TO) if column["fieldname"] not in existing]
    if missing:
        for column in missing:
            doctype.append("fields", dict(column, in_list_view=1))
        doctype.save()


def configure_product_line_terms():
    doctype = "CRM Products"
    create_custom_fields({doctype: [{
        "fieldname": PRODUCT_TERM_FIELD, "label": "Subscription Months", "fieldtype": "Int",
        "insert_after": "product_name", "non_negative": 1,
        "description": "Enter the term when it is not specified by the catalog product or product name.",
    }]}, update=True)
    meta = frappe.get_meta(doctype, cached=False)
    name = meta.get_field("product_name")
    if name.fetch_from != "product_code.product_name":
        make_property_setter(doctype, "product_name", "fetch_from", "product_code.product_name", "Data")
    if not name.fetch_if_empty:
        make_property_setter(doctype, "product_name", "fetch_if_empty", 1, "Check")


def configure_appointment_columns():
    converted = 0
    for name in APPOINTMENT_TYPES:
        if not frappe.db.exists("DocType", name):
            continue
        doctype = frappe.get_doc("DocType", name)
        fields = {field.fieldname: field for field in doctype.fields}
        old_end = fields.get("ends_at")
        if old_end and frappe.db.sql(f"""
            SELECT 1 FROM `tab{name}` WHERE ends_at IS NOT NULL AND (starts_at IS NULL OR ends_at < starts_at) LIMIT 1
        """):
            frappe.throw(_("An existing appointment has an end time before its start or no start time."))

        service = fields["service"]
        needs_save = service.options != APPOINTMENT_SERVICE_OPTIONS
        service.options = APPOINTMENT_SERVICE_OPTIONS
        if APPOINTMENT_DURATION["fieldname"] not in fields:
            duration = doctype.append("fields", dict(APPOINTMENT_DURATION, in_list_view=1))
            doctype.fields.pop()
            doctype.fields.insert(fields["starts_at"].idx, duration)
            for index, field in enumerate(doctype.fields, 1):
                field.idx = index
            needs_save = True
        if needs_save:
            doctype.save()
        if old_end:
            frappe.db.sql(f"""
                UPDATE `tab{name}` SET appointment_duration=TIMESTAMPDIFF(SECOND, starts_at, ends_at)
                WHERE ends_at IS NOT NULL AND COALESCE(appointment_duration,0)=0
            """)
            converted += frappe.db._cursor.rowcount
            doctype.remove(old_end)
            doctype.save()
    return converted


def apply():
    configure_payment_entry_columns()
    configure_appointment_columns()
    configure_product_line_terms()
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
    definitions["CRM Deal"].extend(PAYMENT_COMMENT_FIELDS.values())
    create_custom_fields(definitions, update=True)
    configure_address_fields()
    mark_deal_value_calculated()
    return {doctype: len(fields) for doctype, fields in FIELDS.items()}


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


CREDIT_CARD_METHOD = ("custom_credit_card_payment", "custom_credit_card_installment_amount",
                      "custom_credit_card_installment_count", "custom_total_credit_card_payments")
INSTALLMENT_METHODS = (
    CREDIT_CARD_METHOD,
    ("custom_recurring_card_payment", "custom_recurring_card_payment_amount",
     "custom_recurring_card_payment_count", "custom_total_recurring_card_payments"),
    ("custom_paypal_payment", "custom_paypal_payment_amount",
     "custom_paypal_payment_count", "custom_total_paypal_payments"),
    ("custom_cash_payment", "custom_cash_installment_amount",
     "custom_cash_installment_count", "custom_total_cash_payments"),
)
PAYMENT_TERMS_INPUTS = tuple(field for method in INSTALLMENT_METHODS for field in method[:3])
PAYMENT_COMMENT_FIELDS = {
    enabled: {
        "fieldname": f"{enabled}_comments",
        "label": f"{method} Comments",
        "fieldtype": "Small Text",
        "description": "",
        "insert_after": total,
    }
    for method, (enabled, _, _, total) in zip(PAYMENT_METHOD_NAMES, INSTALLMENT_METHODS, strict=True)
}


def configure_payment_comments():
    create_custom_fields({"CRM Deal": list(PAYMENT_COMMENT_FIELDS.values())}, update=True)


def imported_credit_card_total(doc):
    _, rate, count, total = CREDIT_CARD_METHOD
    return flt(flt(doc.get(rate)) * cint(doc.get(count)), doc.precision(total))


def calculate_product_amounts(row, *, net_target=None):
    row.amount = flt(flt(row.qty) * flt(row.rate), row.precision("amount"))
    if net_target is not None:
        row.net_amount = flt(net_target, row.precision("net_amount"))
        if not row.amount and row.net_amount:
            frappe.throw(_("Set a rate and quantity before entering a nonzero Net Amount."))
        row.discount_amount = flt(row.amount - row.net_amount, row.precision("discount_amount"))
        row.discount_percentage = flt(row.discount_amount * 100 / row.amount, 9) if row.amount else 0
        return
    row.discount_amount = flt(row.amount * flt(row.discount_percentage) / 100, row.precision("discount_amount"))
    row.net_amount = flt(row.amount - row.discount_amount, row.precision("net_amount"))


def calculate_product_totals(doc):
    before = doc.get_doc_before_save()
    previous = {row.name: row for row in before.products} if before else {}
    for row in doc.products:
        original = previous.get(row.name)
        edited_net = (row.get("net_amount") not in (None, "") and (
            (not original and row.get("discount_percentage") in (None, ""))
            or (original and flt(row.net_amount) != flt(original.net_amount)
                and all(flt(row.get(field)) == flt(original.get(field))
                        for field in ("qty", "rate", "discount_percentage")))
        ))
        calculate_product_amounts(row, net_target=row.net_amount if edited_net else None)
    doc.total = flt(sum(row.amount for row in doc.products), doc.precision("total"))
    doc.net_total = flt(sum(row.net_amount for row in doc.products), doc.precision("net_total"))
    doc.deal_value = flt(doc.net_total, doc.precision("deal_value"))


def calculate_deal_fields(doc, *, validate_plan=True):
    calculate_product_totals(doc)
    for enabled, rate, count, total in INSTALLMENT_METHODS:
        if doc.get(count) is None or doc.get(count) == "":
            doc.set(count, 1)
        active = cint(doc.get(enabled))
        if validate_plan and active and cint(doc.get(count)) < 1:
            frappe.throw(_("{0} needs at least one installment.").format(doc.meta.get_label(enabled)))
        value = flt(doc.get(rate)) * cint(doc.get(count)) if active else 0
        doc.set(total, flt(value, doc.precision(total)))

    precision = doc.precision("deal_value")
    payment_plan_total = flt(
        sum(doc.get(total) for _, _, _, total in INSTALLMENT_METHODS),
        precision,
    )
    if validate_plan and payment_plan_total != doc.deal_value:
        payments = fmt_money(payment_plan_total, precision=precision, currency=doc.currency)
        products = fmt_money(doc.deal_value, precision=precision, currency=doc.currency)
        frappe.throw(_("Payment methods total {0}. They must add up to the Deal Value of {1}.").format(payments, products))

    if any(flt(row.amount) < 0 for row in doc.custom_payments):
        frappe.throw(_("Received payment amounts cannot be negative."))
    doc.custom_outstanding_balance = flt(
        doc.deal_value - sum(flt(row.amount) for row in doc.custom_payments),
        doc.precision("custom_outstanding_balance"),
    )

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
