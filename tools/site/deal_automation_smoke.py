import os
import sys
from unittest.mock import patch

import frappe
from frappe.automation_engine.runner import execute_automation
from frappe.utils import getdate

from rutv_crm_pipeline import deals, legacy_deals
from rutv_crm_pipeline.automation import SyncRenewalCallback


def invalid_save(doc, message):
    frappe.db.savepoint("invalid_deal")
    try:
        doc.save()
    except frappe.ValidationError as exc:
        assert message in str(exc), str(exc)
        frappe.db.rollback(save_point="invalid_deal")
        doc.reload()
    else:
        raise AssertionError(f"Expected validation error: {message}")


def queue_for(title, doc):
    flow = frappe.db.get_value("Automation Flow", {"title": f"RuTV | {title}", "enabled": 1}, "name")
    assert flow, title
    return frappe.db.get_value("Automation Trigger Queue", {
        "automation": flow, "ref_doctype": doc.doctype, "ref_name": doc.name, "status": "Pending",
    }, "name")


def task_for(deal):
    name = frappe.db.get_value("CRM Task", {"custom_rutv_task_key": f"{deal.name}:renewal-callback"}, "name")
    return frappe.get_doc("CRM Task", name) if name else None


def smoke():
    staff = frappe.get_doc({
        "doctype": "User", "email": "rutv-deal-automation-qa@example.invalid",
        "first_name": "Automation Test", "send_welcome_email": 0, "roles": [{"role": "Sales User"}],
    }).insert().name
    frappe.set_user(staff)
    lead = frappe.new_doc("CRM Lead", first_name="Automation Test").insert()
    assert lead.lead_owner == staff
    notification = queue_for("Notify new Lead Owner", lead)
    assert notification
    execute_automation(notification)
    if not lead.reload().custom_rutv_owner_notified:
        run = frappe.get_doc("Automation Run", {"queue_row": notification})
        raise AssertionError([(step.step_key, step.status, step.message, step.detail) for step in run.steps])
    assert frappe.db.count("CRM Notification", {"reference_name": lead.name, "to_user": staff,
                                                "notification_text": "New Lead assigned to you"}) == 1
    assert not frappe.db.exists("Automation Flow", {"title": "RuTV | Notify first assigned Lead Owner", "enabled": 1})
    frappe.set_user("Administrator")

    contact = frappe.get_doc({
        "doctype": "Contact", "first_name": "Deal", "last_name": "Automation Test",
        "custom_identity_document_number": "123456789",
        "phone_nos": [{"phone": "+972500000018", "is_primary_mobile_no": 1}],
    }).insert()
    product = frappe.get_doc({
        "doctype": "CRM Product", "product_code": "RUTV-AUTOMATION-QA", "product_name": "Automation Test",
        "custom_rutv_subscription_months": 12,
    }).insert()
    deal = frappe.get_doc("CRM Deal", deals.create({
        "contact": contact.name, "custom_sales_pipeline": "In-Person Sales",
        "products": [{"product_code": product.name, "product_name": product.product_name, "qty": 1, "rate": 25}],
        "custom_cash_payment": 1, "custom_cash_installment_amount": 25,
    }))
    deal.status = "Meeting Scheduled"
    invalid_save(deal, "Meeting Scheduled")
    deal.status = "Meeting Did Not Take Place"
    deal.lost_reason = frappe.db.get_value("CRM Lost Reason", {}, "name")
    deal.lost_notes = "Testing the retired stage guard"
    invalid_save(deal, "Meeting Did Not Take Place")
    historical = frappe.get_doc("CRM Deal", frappe.db.get_value("CRM Deal", {"status": "Meeting Did Not Take Place"}))
    historical.save()
    assert historical.status == "Meeting Did Not Take Place"
    historical.status = "Deal Draft"
    historical.save()

    assert not deal.custom_subscription_start_date
    deal.status = "Deal Agreed"
    invalid_save(deal, "Enter the Subscription Start Date")
    deal.custom_subscription_start_date = "2025-01-01"
    deal.save()
    assert not deal.custom_rutv_inclusive_end
    deal.status = "Deal Agreed"
    deal.save()
    assert getdate(deal.custom_rutv_inclusive_end) == getdate("2025-12-31")
    assert deal.custom_rutv_latest_agreement

    with patch("rutv_crm_pipeline.automation.nowdate", return_value="2026-01-01"):
        deal.status = "Deal Finalized"
        deal.save()
        queued = queue_for("Create renewal callback at finalization", deal)
        assert queued and not task_for(deal)
        execute_automation(queued)
        callback = task_for(deal)
        assert callback and getdate(callback.due_date) == getdate("2026-01-01")
        SyncRenewalCallback().execute(deal, {"from_finalization": True}, {})
        assert task_for(deal).name == callback.name
    with patch("rutv_crm_pipeline.automation.nowdate", return_value="2026-01-02"):
        deal.reload().custom_rutv_callback_owner = staff
        deal.save()
        execute_automation(queue_for("Sync renewal callback", deal))
        assert task_for(deal).assigned_to == staff and task_for(deal).due_date == callback.due_date
        deal.reload()
        deal.status = "Deal Draft"
        deal.save()
        execute_automation(queue_for("Sync renewal callback", deal))
        assert task_for(deal).status == "Canceled"
        SyncRenewalCallback().execute(deal, {"from_finalization": True}, {})
        assert task_for(deal).status == "Canceled"
        deal.reload()
        deal.status = "Deal Finalized"
        deal.save()
        execute_automation(queue_for("Create renewal callback at finalization", deal))
        callback.reload()
        assert callback.status == "Todo"
        callback.status = "Done"
        callback.save()
        SyncRenewalCallback().execute(deal, {"from_finalization": True}, {})
        assert callback.reload().status == "Done"

    deal.reload().status = "Contract Renewed"
    deal.save()
    renewal = frappe.get_doc("CRM Deal", deals.find_renewal(deal.name))
    assert getdate(renewal.custom_subscription_start_date) == getdate("2026-01-01")
    assert not renewal.custom_rutv_inclusive_end

    imported = frappe.get_doc("CRM Deal", frappe.db.get_value("CRM Deal", {
        "custom_bitrix_imported": 1, "status": "New", "custom_subscription_start_date": ["is", "not set"],
    }))
    assert legacy_deals.START_DATE in legacy_deals.deal_policy(imported.name)["fields"]
    imported.status = "Deal Finalized"
    invalid_save(imported, "A Subscription End Date is required")
    imported.status = "Deal Agreed"
    invalid_save(imported, "Enter the Subscription Start Date")
    imported.custom_subscription_start_date = "2030-01-01"
    imported.save()
    assert getdate(imported.reload().custom_subscription_start_date) == getdate("2030-01-01")
    assert not imported.custom_rutv_inclusive_end
    SyncRenewalCallback().execute(imported, {}, {})
    assert not task_for(imported)
    print("Staging passed: retired stages, Lead notification, manual and renewal dates, imported edits, and callback lifecycle.")


if __name__ == "__main__":
    site = sys.argv[1]
    if not site.endswith("-staging.local"):
        raise ValueError("Run these write-and-rollback checks on staging.")
    os.chdir("sites")
    frappe.init(site=site)
    frappe.connect()
    frappe.set_user("Administrator")
    try:
        smoke()
    finally:
        frappe.db.rollback()
        frappe.destroy()
