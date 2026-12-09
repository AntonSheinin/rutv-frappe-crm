import os
import sys
import uuid
from io import BytesIO

import frappe
from pypdf import PdfReader

from crm.fcrm.doctype.crm_deal.crm_deal import create_deal
from crm.fcrm.doctype.crm_form_script.crm_form_script import get_form_script
from rutv_crm_pipeline.agreements import NUMBER_FIELD, PREFIX, PRINT_FORMAT, SCRIPT, open_agreement

os.chdir("sites")
frappe.init(site=sys.argv[1])
frappe.connect()
frappe.set_user("Administrator")
frappe.conf.mute_emails = True
frappe.conf.automation_disabled = 1
frappe.local.form_dict = frappe._dict()

before = frappe.db.sql("SELECT current FROM tabSeries WHERE name=%s", (PREFIX,))[0][0]
try:
    assert frappe.db.get_value("CRM Form Script", SCRIPT, "enabled")
    scripts = get_form_script("CRM Deal")
    assert "open_agreement" in " ".join(scripts if isinstance(scripts, list) else [scripts])
    field = frappe.get_meta("CRM Deal").get_field(NUMBER_FIELD)
    assert field.read_only and field.no_copy
    sales = frappe.get_doc({
        "doctype": "User", "email": f"agreement-check-{uuid.uuid4().hex}@example.invalid",
        "first_name": "Agreement Check", "send_welcome_email": 0, "user_type": "System User",
        "roles": [{"role": "Sales User"}],
    }).insert().name
    frappe.set_user(sales)
    address = frappe.get_doc({
        "doctype": "Address", "address_title": "Agreement Check", "address_line1": "1 Example",
        "city": "Haifa", "country": "Israel",
    }).insert()
    contact = frappe.get_doc({
        "doctype": "Contact", "first_name": "Agreement Check", "address": address.name,
        "custom_identity_document_number": "000123456",
    }).insert()
    base = {
        "contact": contact.name, "custom_sales_pipeline": "Phone Sales",
        "custom_deal_type": "New Sale", "deal_owner": sales,
        "custom_subscription_start_date": "2026-11-29", "custom_subscription_term_months": 1,
        "custom_contract_comments": "Rollback-only agreement smoke test",
        "custom_credit_card_installment_count": 3, "custom_credit_card_installment_amount": 80,
    }
    first, second, legacy = [create_deal(base.copy()) for _ in range(3)]
    frappe.db.set_value("CRM Deal", legacy, NUMBER_FIELD, "LEGACY-51")
    assert open_agreement(legacy)["number"] == "LEGACY-51"
    for_print = {"doctype": "CRM Deal", "name": first, "print_format": PRINT_FORMAT, "no_letterhead": 1}
    assert "RUTV-" not in frappe.get_print(**for_print)
    for name in (first, second):
        deal = frappe.get_doc("CRM Deal", name)
        deal.status = "Deal Agreed"
        deal.save()
    n1, n2 = (f"RUTV-{index:05d}" for index in (before + 1, before + 2))
    assert open_agreement(first)["number"] == n1
    assert open_agreement(first)["number"] == n1
    assert open_agreement(second)["number"] == n2
    assert frappe.db.get_value("CRM Deal", first, NUMBER_FIELD) == n1

    html = frappe.get_print(**for_print)
    for expected in (n1, "000123456", "1 Example", "240", "Rollback-only agreement smoke test"):
        assert expected in html, expected
    pdf = frappe.get_print(**for_print, as_pdf=True)
    pages = PdfReader(BytesIO(pdf)).pages
    assert any(n1 in page.extract_text() for page in pages), "Agreement number missing from server PDF"

    deal = frappe.get_doc("CRM Deal", first)
    deal.custom_contract_number = n2
    try:
        deal.save()
    except frappe.ValidationError as exc:
        assert "agreement action" in str(exc)
    else:
        raise AssertionError("Saved number can be changed")
    frappe.set_user("Guest")
    try:
        open_agreement(first)
    except frappe.PermissionError:
        pass
    else:
        raise AssertionError("Guest had access to the agreement")
    print(f"Verified {n1} then {n2}, stable reprint, legacy number, permissions, live HTML and PDF.")
finally:
    frappe.db.rollback()
    frappe.set_user("Administrator")
    assert frappe.db.sql("SELECT current FROM tabSeries WHERE name=%s", (PREFIX,))[0][0] == before
    frappe.destroy()
