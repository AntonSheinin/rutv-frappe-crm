from io import BytesIO
import json
import os

import frappe
from pypdf import PdfReader
from crm.api.activities import get_deal_activities

from rutv_crm_pipeline import agreements, deals, layouts
from rutv_crm_pipeline.automation import SyncRenewalCallback

os.chdir("sites")
frappe.init(site="rollout-r36.local")
frappe.connect()
frappe.set_user("Administrator")

try:
    for past in frappe.get_all(agreements.AGREEMENT, pluck="name"):
        agreement = frappe.get_doc(agreements.AGREEMENT, past)
        deal = frappe.get_doc("CRM Deal", agreement.deal)
        pdf = frappe.get_doc("File", agreement.custom_pdf_file)
        assert pdf.file_name == f"{past}.pdf" and pdf.is_private
        assert PdfReader(BytesIO(pdf.get_content())).pages
        assert deal.lead_name == agreements.agreement_title(agreement)
        queue = frappe.get_doc("Email Queue", agreement.custom_agreement_email_queue)
        assert queue.status == "Sent"
        assert frappe.db.count("Email Queue", {"reference_name": past}) == 1
        assert queue.communication == agreement.get(agreements.COMMUNICATION_FIELD)
        event = frappe.get_doc("Communication", queue.communication)
        assert (event.reference_doctype, event.reference_name, event.delivery_status) == ("CRM Deal", deal.name, "Sent")
        activities, *_ = get_deal_activities(deal.name)
        email_activity = next(item for item in activities if item.get("name") == event.name)
        assert email_activity["data"]["attachments"]
        if deal.status == "Deal Finalized":
            task = frappe.get_doc("CRM Task", deal.custom_rutv_callback)
            assert task.assigned_to == (deal.custom_rutv_callback_owner or deal.deal_owner)
            assert task.reference_docname == deal.name

    assert not any(s["label"] == "Follow-up" for tab in layouts.get_fields_layout("CRM Deal", "Data Fields")
                   for s in tab["sections"])
    script = frappe.db.get_value("CRM Form Script", agreements.SCRIPT, "script")
    assert "View Agreement PDF" in script
    assert "Download Agreement PDF" not in script and "Agreement Email Status" not in script

    product = frappe.get_doc({"doctype": "CRM Product", "product_code": "EMAIL-QA",
                             "product_name": "Email QA", "custom_rutv_subscription_months": 12}).insert()
    contact = frappe.get_doc({"doctype": "Contact", "first_name": "Review",
                             "last_name": "Tester", "custom_identity_document_number": "123456789",
                             "phone_nos": [{"phone": "+972500000014", "is_primary_mobile_no": 1}],
                             "email_ids": [{"email_id": "agreement-qa@example.invalid", "is_primary": 1}]}).insert()
    template = frappe.get_doc("Email Template", agreements.EMAIL_TEMPLATE)
    assert template.enabled
    template.subject = "Test template {{ custom_contract_number }}"
    template.save()
    deal = frappe.get_doc("CRM Deal", deals.create({
        "contact": contact.name, "products": [{"product_code": product.name, "product_name": product.product_name, "qty": 1, "rate": 250}],
        "custom_cash_payment": 1, "custom_cash_installment_amount": 250, "custom_cash_installment_count": 1,
    }))
    deal.custom_subscription_start_date = "2030-01-01"
    deal.status = "Deal Agreed"
    deal.save()
    deal.reload()
    agreement = frappe.get_doc(agreements.AGREEMENT, deal.custom_rutv_latest_agreement)
    assert deal.lead_name == f"{agreement.name} Tester Review"
    assert deal.custom_rutv_agreement_pdf == f"/private/files/{agreement.name}.pdf"
    assert agreement.custom_agreement_email_queue, agreement.custom_delivery_error
    queue = frappe.get_doc("Email Queue", agreement.custom_agreement_email_queue)
    event = frappe.get_doc("Communication", queue.communication)
    assert event.reference_name == deal.name and event.subject == f"Test template {agreement.name}"
    assert event.delivery_status == "Sending"
    assert json.loads(queue.attachments)[0]["fid"] == agreement.custom_pdf_file
    linked = frappe.get_doc("File", {"attached_to_doctype": "Communication", "attached_to_name": event.name})
    assert linked.file_url == deal.custom_rutv_agreement_pdf
    assert linked.get_content() == frappe.get_doc("File", agreement.custom_pdf_file).get_content()
    queue.update_status("Sent")
    assert event.reload().delivery_status == "Sent"
    deal.status = "Deal Finalized"
    deal.save()
    SyncRenewalCallback().execute(deal, {"from_finalization": True}, {})
    assert deal.reload().custom_rutv_callback
    owner = frappe.db.get_value("CRM Task", deal.custom_rutv_callback, "assigned_to")
    assert owner == deal.deal_owner
    print("Verified existing sent activity, editable template, agreed name, clean attachment filenames, and renewal reminders.")
finally:
    frappe.db.rollback()
    frappe.destroy()
