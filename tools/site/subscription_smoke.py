from io import BytesIO
import os
import sys

import frappe
from frappe.utils import getdate
from pypdf import PdfReader

from rutv_crm_pipeline import deals
from rutv_crm_pipeline.automation import SyncRenewalCallback
from rutv_crm_pipeline.layouts import get_fields_layout

os.chdir("sites")
frappe.init(site=sys.argv[1])
frappe.connect()
frappe.set_user("Administrator")

try:
    meta = frappe.get_meta("CRM Deal")
    assert meta.get_field("custom_rutv_inclusive_end").label == "Inclusive Subscription End"
    assert not meta.has_field("custom_subscription_end_date")
    assert not meta.has_field("custom_subscription_term_months")
    assert frappe.db.get_value("CRM Product", "SB12", "custom_rutv_subscription_months") == 12
    assert all(not any(
        f["fieldname"] == "custom_subscription_end_date"
        for t in get_fields_layout("CRM Deal", layout) for s in t["sections"]
        for c in s["columns"] for f in c["fields"]
    ) for layout in ("Quick Entry", "Data Fields"))

    product = frappe.get_doc({
        "doctype": "CRM Product", "product_code": "ONE-END-DATE-QA", "product_name": "Dates QA",
        "custom_rutv_subscription_months": 12,
    }).insert()
    addon = frappe.get_doc({
        "doctype": "CRM Product", "product_code": "END-DATE-ADDON-QA", "product_name": "Add-on QA",
        "custom_rutv_subscription_months": 0,
    }).insert()
    shorter = frappe.get_doc({
        "doctype": "CRM Product", "product_code": "END-DATE-SHORT-QA", "product_name": "Three Months QA",
        "custom_rutv_subscription_months": 3,
    }).insert()
    contact = frappe.get_doc({
        "doctype": "Contact", "first_name": "Dates", "last_name": "Tester",
        "custom_identity_document_number": "123456789",
        "phone_nos": [{"phone": "+972500000018", "is_primary_mobile_no": 1}],
    }).insert()
    deal = frappe.get_doc("CRM Deal", deals.create({
        "contact": contact.name,
        "products": [
            {"product_code": addon.name, "product_name": addon.product_name, "qty": 1, "rate": 25},
            {"product_code": shorter.name, "product_name": shorter.product_name, "qty": 1, "rate": 50},
            {"product_code": product.name, "product_name": product.product_name, "qty": 1, "rate": 250},
        ],
        "custom_cash_payment": 1, "custom_cash_installment_count": 1, "custom_cash_installment_amount": 325,
        "custom_subscription_start_date": "2030-02-01",
    }))
    assert not deal.custom_rutv_inclusive_end
    deal.custom_subscription_start_date = "2030-01-01"
    deal.save()
    assert not deal.custom_rutv_inclusive_end
    deal.status = "Deal Agreed"
    deal.save()
    deal.reload()
    assert deal.custom_rutv_inclusive_end == getdate("2030-12-31")
    agreement_file = frappe.db.get_value("RuTV Agreement", deal.custom_rutv_latest_agreement, "custom_pdf_file")
    content = frappe.get_doc("File", agreement_file).get_content()
    reader = PdfReader(BytesIO(content))
    assert len(reader.pages) == 1 and deal.get_formatted("custom_rutv_inclusive_end") in reader.pages[0].extract_text()
    frappe.db.savepoint("issued_dates")
    deal.custom_subscription_start_date = "2030-02-01"
    try:
        deal.save()
    except frappe.ValidationError as error:
        assert "fixed once the agreement" in str(error)
        frappe.db.rollback(save_point="issued_dates")
        deal.reload()
    else:
        raise AssertionError("An issued agreement's subscription date changed.")

    deal.status = "Deal Finalized"
    deal.save()
    SyncRenewalCallback().execute(deal, {"from_finalization": True}, {})
    reminder = frappe.get_doc("CRM Task", deal.reload().custom_rutv_callback)
    assert getdate(reminder.due_date) == getdate("2030-12-25")
    deal.status = "Contract Renewed"
    deal.save()
    renewal = frappe.get_doc("CRM Deal", deals.renewal_defaults(deal.name)["renewal_deal"])
    assert getdate(renewal.custom_subscription_start_date) == getdate("2031-01-01")
    assert not renewal.meta.has_field("custom_subscription_term_months")
    assert not renewal.custom_rutv_inclusive_end
    print("Verified date calculation at Deal Agreed, preserved PDF dates, reminder, and renewal prefill.")
finally:
    frappe.db.rollback()
    frappe.destroy()
