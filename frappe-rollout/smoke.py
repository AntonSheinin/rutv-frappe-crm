import hashlib
import io
import json
import os
import sys

import frappe
from pypdf import PdfReader
from frappe.automation_engine.actions.base import get_action
from frappe.automation_engine.dispatch import matches_rule

from rutv_crm_pipeline import agreements, deals, layouts
from rutv_crm_pipeline.phone_matching import normalize

os.chdir("sites")
site = sys.argv[1]
assert site == "rollout-r32.local"
frappe.init(site=site)
frappe.connect()
frappe.set_user("Administrator")
frappe.clear_cache()
try:
    series = frappe.db.get_value("Series", "RUTV-", "current", order_by=None)
    expected_number = f"RUTV-{series + 1:05d}"
    for doctype in ("CRM Lead", "Contact", "CRM Deal"):
        for layout in ("Quick Entry", "Data Fields"):
            tabs = layouts.get_fields_layout(doctype, layout)
            fields = {f["fieldname"]: f for tab in tabs for s in tab["sections"]
                      for c in s["columns"] for f in c["fields"]}
            assert not any("original" in field or field == "custom_city" for field in fields)
            if doctype == "CRM Lead":
                assert "products" not in fields and "custom_repeat_inquiry" in fields
            if doctype == "Contact":
                assert fields["custom_identity_document_number"]["reqd"] and "custom_repeat_inquiry" not in fields
            if doctype == "CRM Deal":
                assert bool(fields["products"].get("read_only_depends_on")) == (layout == "Data Fields")
                assert not fields["custom_payments"]["read_only"]
                assert fields["custom_cash_installment_count"]["default"] == "1"
            layouts.get_sidepanel_sections(doctype)

    rows = {"CRM Product": {"product_code": "ROLLOUT-QA", "product_name": "Тестовый пакет",
                            "custom_rutv_subscription_months": 3},
            "Address": {"address_title": "Rollout QA", "address_type": "Billing",
                        "address_line1": "QA Street 12", "city": "Tel Aviv"}}
    for doctype, values in rows.items():
        frappe.get_doc({"doctype": doctype, **values}).insert()
    lead = frappe.get_doc({"doctype": "CRM Lead", "first_name": "Rollout", "last_name": "QA",
                          "mobile_no": "+972500000001", "status": "New",
                          "custom_address": "Rollout QA-Billing"}).insert()
    contact = frappe.get_doc({"doctype": "Contact", "first_name": "Rollout", "last_name": "QA",
                             "custom_identity_document_number": "123456789",
                             "phone_nos": [{"phone": "+972500000001", "is_primary_mobile_no": 1}],
                             "email_ids": [{"email_id": "rollout-qa@example.invalid", "is_primary": 1}]}).insert()

    def rejects(func, content):
        frappe.db.savepoint("qa_expected_failure")
        try:
            func()
        except frappe.ValidationError as error:
            assert content in str(error), str(error)
            frappe.db.rollback(save_point="qa_expected_failure")
        else:
            raise AssertionError("Expected validation failure: " + content)

    params = {"contact": contact.name, "products": [{"product_code": "ROLLOUT-QA",
              "product_name": "Тестовый пакет", "qty": 2, "rate": 125, "discount_percentage": 20}],
              "custom_contract_comments": "Проверка комментария",
              "custom_credit_card_installment_amount": 1000, "custom_paypal_payment_amount": 1000,
              "custom_recurring_card_payment": 1, "custom_recurring_card_payment_amount": 50,
              "custom_recurring_card_payment_count": 3, "custom_cash_payment": 1,
              "custom_cash_installment_amount": 25, "custom_cash_installment_count": 2}
    rejects(lambda: deals.create({"contact": contact.name}, lead=lead.name), "Add at least one product")
    rejects(lambda: deals.create(dict(params, custom_cash_installment_amount=1), lead=lead.name), "must add up")
    assert not frappe.db.get_value("CRM Lead", lead.name, "converted")
    deal = frappe.get_doc("CRM Deal", deals.create(params, lead=lead.name))
    assert frappe.db.get_value("CRM Lead", lead.name, "converted")
    assert (deal.status, deal.custom_sales_pipeline, deal.custom_deal_type) == ("New", "Phone Sales", "New Sale")
    assert deal.currency == "ILS" and deal.deal_value == 200
    assert deal.custom_outstanding_balance == 200
    assert (deal.custom_total_credit_card_payments, deal.custom_total_recurring_card_payments,
            deal.custom_total_paypal_payments, deal.custom_total_cash_payments) == (0, 150, 0, 50)
    assert deal.custom_credit_card_installment_count == deal.custom_paypal_payment_count == 1
    assert frappe.db.get_value("Contact", contact.name, "address") == lead.custom_address

    deal.append("custom_payments", {"amount": -125})
    rejects(deal.save, "Received payment amounts cannot be negative")
    assert deal.reload().custom_outstanding_balance == 200
    deal.append("custom_payments", {"amount": 125})
    deal.save()
    assert deal.reload().custom_outstanding_balance == 75
    deal.append("custom_payments", {"amount": 75})
    deal.save()
    assert deal.reload().custom_outstanding_balance == 0
    deal.custom_cash_installment_amount = 5
    rejects(deal.save, "set when the deal is created")
    deal.reload()
    deal.products[0].rate = 100
    rejects(deal.save, "set when the deal is created")
    deal.reload()
    deal.status = "Deal Finalized"
    rejects(deal.save, "Move the deal to Deal Agreed")
    deal.reload()
    deal.custom_subscription_start_date = "2030-01-01"
    deal.status = "Deal Agreed"
    deal.save()
    deal.reload()
    assert deal.custom_rutv_inclusive_end
    assert deal.custom_rutv_business_close and not deal.custom_rutv_callback
    assert deal.custom_contract_number == expected_number, deal.custom_contract_number
    assert frappe.db.count(agreements.AGREEMENT, {"deal": deal.name}) == 1
    issued = frappe.get_doc(agreements.AGREEMENT, deal.custom_rutv_latest_agreement)
    assert issued.issue_stage == "Deal Agreed"
    pdf = frappe.get_doc("File", issued.custom_pdf_file)
    assert pdf.is_private and pdf.attached_to_name == deal.name
    content = pdf.get_content()
    text = " ".join(" ".join(page.extract_text().split()) for page in PdfReader(io.BytesIO(content)).pages)
    for label in (expected_number, "Наличные", "Регулярный", "Проверка", "Тестовый",
                  "Скидка", "Цена за единицу", "125.00", "200.00"):
        assert label in text, text
    print("Agreement PDF attached:", len(content), hashlib.sha256(content).hexdigest())
    issued.reload()
    assert issued.custom_agreement_email_queue, issued.custom_delivery_error
    queue = frappe.get_doc("Email Queue", issued.custom_agreement_email_queue)
    assert queue.recipients[0].recipient == "rollout-qa@example.invalid"
    assert json.loads(queue.attachments)[0]["fid"] == pdf.name
    assert isinstance(queue, agreements.AgreementEmailQueue)
    dates = (deal.custom_subscription_start_date, deal.custom_rutv_inclusive_end,
             deal.custom_rutv_business_close)
    deal.status = "Deal Finalized"
    deal.save()
    deal.reload()
    assert (deal.custom_subscription_start_date, deal.custom_rutv_inclusive_end,
            deal.custom_rutv_business_close) == dates
    assert frappe.db.count("Email Queue", {"reference_doctype": issued.doctype, "reference_name": issued.name}) == 1
    assert frappe.get_doc("File", pdf.name).get_content() == content
    queue.update_status("Error", retry=3)
    assert agreements.delivery_status(deal.name) == {"status": "Error", "can_retry": True}
    agreements.retry_email(deal.name)
    assert frappe.db.get_value("Email Queue", queue.name, ["status", "retry"]) == ("Not Sent", 0)
    queue.update_status("Error", retry=3)
    frappe.db.delete("Email Queue", {"name": queue.name})
    agreements.retry_email(deal.name)
    refreshed = issued.reload()
    assert refreshed.custom_agreement_email_queue != queue.name
    queue = frappe.get_doc("Email Queue", refreshed.custom_agreement_email_queue)
    assert json.loads(queue.attachments)[0]["fid"] == pdf.name
    queue.update_status("Sent")
    frappe.db.delete("Email Queue", {"name": queue.name})
    assert agreements.delivery_status(deal.name) == {"status": "Sent", "can_retry": False}
    agreements.retry_email(deal.name)
    assert frappe.db.count("Email Queue", {"reference_doctype": issued.doctype, "reference_name": issued.name}) == 0
    # A missing in-flight queue has an unknown outcome and must not be duplicated.
    frappe.db.set_value(agreements.AGREEMENT, issued.name, agreements.DELIVERY_FIELD, "Sending")
    assert not agreements.delivery_status(deal.name)["can_retry"]
    agreements.retry_email(deal.name)
    assert frappe.db.count("Email Queue", {"reference_doctype": issued.doctype, "reference_name": issued.name}) == 0
    frappe.db.set_value(agreements.AGREEMENT, issued.name, agreements.DELIVERY_FIELD, "Sent")
    agreements.queue_email(issued.name)
    assert frappe.db.count("Email Queue", {"reference_doctype": issued.doctype, "reference_name": issued.name}) == 0
    deal.custom_contract_comments = "Изменено после подписания"
    deal.status = "Contract Renewed"
    deal.save()
    renewed = frappe.get_doc("CRM Deal", deals.renewal_defaults(deal.name)["renewal_deal"])
    assert renewed.contact == contact.name and renewed.products[0].product_code == "ROLLOUT-QA"
    assert renewed.products[0].amount == 250 and renewed.products[0].net_amount == 200
    assert renewed.custom_rutv_renewal_source == deal.name
    assert renewed.deal_value == 200
    assert deals.create({"contact": contact.name, "custom_rutv_renewal_source": deal.name}) == renewed.name
    deal.status = "Deal Finalized"
    deal.save()
    assert deal.custom_contract_number == issued.name
    assert frappe.db.count(agreements.AGREEMENT, {"deal": deal.name}) == 1
    assert frappe.get_doc("File", pdf.name).get_content() == content
    assert frappe.db.get_value("Address", lead.custom_address, "country") == "Israel"

    assert lead.reload().custom_rutv_matched_contact == contact.name
    assert normalize("050\u00a0000-0001") == "+972500000001"
    peer = frappe.get_doc({"doctype": "CRM Lead", "first_name": "Peer QA", "status": "New",
                           "phone": "050-000-0001"}).insert()
    assert peer.custom_rutv_matched_contact == contact.name
    contact.reload().phone_nos[0].phone = "+972500000002"
    contact.save()
    assert contact.custom_rutv_phone_keys == "|+972500000002|"
    assert not lead.reload().custom_rutv_matched_contact
    assert lead.custom_rutv_matched_lead == peer.name
    assert peer.reload().custom_rutv_matched_lead == lead.name
    lead.mobile_no = "+972500000002"
    lead.save()
    assert lead.custom_rutv_matched_contact == contact.name
    assert not peer.reload().custom_rutv_matched_lead

    qa = frappe.get_doc({"doctype": "User", "email": "rutv-sales-qa@example.invalid",
                         "first_name": "RuTV Sales QA", "send_welcome_email": 0,
                         "roles": [{"role": "Sales User"}]}).insert().name
    callback_flow = frappe.get_doc("Automation Flow", {"title": "RuTV | Sync renewal callback"})
    callback_action = get_action("RuTVSyncRenewalCallback")
    callback_action.execute(deal, {}, {})
    assert not deal.reload().custom_rutv_callback
    deal.custom_rutv_callback_owner = qa
    deal.save()
    assert not deal.custom_rutv_callback
    callback_action.execute(deal, {"from_finalization": True}, {})
    task_name = deal.reload().custom_rutv_callback
    assert task_name and frappe.db.get_value("CRM Task", task_name, "assigned_to") == qa
    deal.custom_rutv_callback_owner = "Administrator"
    deal.save()
    assert matches_rule(callback_flow, deal)
    assert frappe.db.exists("Automation Trigger Queue", {
        "automation": callback_flow.name, "ref_name": deal.name,
    })
    callback_action.execute(deal, {}, {})
    assert deal.reload().custom_rutv_callback == task_name
    assert frappe.db.get_value("CRM Task", task_name, "assigned_to") == "Administrator"
    deal.status = "Contract Renewed"
    deal.save()
    callback_action.execute(deal, {}, {})
    assert frappe.db.get_value("CRM Task", task_name, "status") == "Canceled"
    deal.status = "Deal Finalized"
    deal.save()
    callback_action.execute(deal, {"from_finalization": True}, {})
    assert frappe.db.get_value("CRM Task", task_name, "status") == "Todo"
    assert frappe.db.count(agreements.AGREEMENT, {"deal": deal.name}) == 1
    assert frappe.db.count("Email Queue", {"reference_doctype": issued.doctype, "reference_name": issued.name}) == 0

    def agreement_visibility(expected):
        frappe.set_user(qa)
        try:
            assert frappe.has_permission(agreements.AGREEMENT, "read", issued.name) == expected
            assert (issued.name in frappe.get_list(agreements.AGREEMENT, pluck="name")) == expected
        finally:
            frappe.set_user("Administrator")

    # An allowed Deal owner can read the agreement even when someone else issued it.
    frappe.db.set_value("CRM Deal", deal.name, "deal_owner", qa)
    agreement_visibility(True)
    # Issuance ownership grants no access when the deal is out of scope.
    frappe.db.set_value("CRM Deal", deal.name, "deal_owner", "Administrator")
    frappe.db.set_value(agreements.AGREEMENT, issued.name, "owner", qa)
    agreement_visibility(False)
    print("Verified agreements, Deal-scoped permissions, callback reassignment, and phone rematching.")
finally:
    frappe.db.rollback()
    frappe.destroy()

