import os
import sys
from decimal import Decimal

import frappe
from frappe.automation_engine.runner import execute_automation
from frappe.utils import getdate, nowdate

from rutv_crm_pipeline import deals
from rutv_crm_pipeline.customer_fields import INSTALLMENT_METHODS


FLOW_TITLE = "RuTV | Create Payment Control at finalization"
UPDATE_TITLE = "RuTV | Update Payment Control after payment plan changes"


def payment_tasks(deal):
    return frappe.get_all("CRM Task", filters={"custom_rutv_task_key": f"{deal.name}:payment-control"}, pluck="name")


def run_queued(deal, flow):
    queued = frappe.db.get_value("Automation Trigger Queue", {
        "automation": flow, "ref_name": deal.name, "status": "Pending",
    }, "name")
    assert queued
    execute_automation(queued)
    run = frappe.get_doc("Automation Run", {"queue_row": queued})
    assert run.status in {"Success", "Skipped"}, [(step.message, step.detail) for step in run.steps]


def verify():
    flow = frappe.db.get_value("Automation Flow", {"title": FLOW_TITLE, "enabled": 1}, "name")
    update_flow = frappe.db.get_value("Automation Flow", {"title": UPDATE_TITLE, "enabled": 1}, "name")
    assert flow and update_flow
    owner = frappe.get_doc({
        "doctype": "User", "email": "rutv-payment-control-qa@example.invalid",
        "first_name": "Payment Test", "send_welcome_email": 0, "roles": [{"role": "Sales User"}],
    }).insert().name
    contact = frappe.get_doc({
        "doctype": "Contact", "first_name": "Payment", "last_name": "Test",
        "custom_identity_document_number": "123456789",
        "phone_nos": [{"phone": "+972500000029", "is_primary_mobile_no": 1}],
    }).insert()
    product = frappe.get_doc({
        "doctype": "CRM Product", "product_code": "RUTV-PAYMENT-CONTROL-QA", "product_name": "Payment Test",
        "custom_rutv_subscription_months": 12,
    }).insert()

    def agree(terms):
        payments = {}
        total = Decimal(0)
        for index, (amount, installments) in terms.items():
            enabled, amount_field, count, _ = INSTALLMENT_METHODS[index]
            payments.update({enabled: 1, amount_field: amount, count: installments})
            total += Decimal(amount) * installments
        deal = frappe.get_doc("CRM Deal", deals.create({
            **payments,
            "contact": contact.name,
            "deal_owner": owner,
            "products": [{"product_code": product.name, "product_name": product.product_name,
                          "qty": 1, "rate": float(total)}],
            "custom_subscription_start_date": nowdate(),
        }))
        deal.status = "Deal Agreed"
        deal.save()
        assert not payment_tasks(deal)
        return deal

    def finalize(deal):
        deal.reload().status = "Deal Finalized"
        deal.save()
        run_queued(deal, flow)

    one = agree({0: ("125.50", 1)})
    finalize(one)
    task = frappe.get_doc("CRM Task", payment_tasks(one)[0])
    assert task.title == "Payment Control - 125.50 ILS"
    assert task.owner == task.assigned_to == owner
    assert task.status == "Todo" and task.all_day
    assert getdate(task.due_date) == getdate(task.creation)
    assert "Credit Card" in task.description and "125.50 ILS" in task.description
    assert task.reference_doctype == "CRM Deal" and task.reference_docname == one.name

    mixed = agree({0: ("25.55", 3), 1: ("103.10", 1), 2: ("49.75", 1), 3: ("15.05", 1)})
    finalize(mixed)
    task = frappe.get_doc("CRM Task", payment_tasks(mixed)[0])
    assert task.title == "Payment Control - 167.90 ILS"
    for label in ("Recurring Card", "103.10 ILS", "PayPal", "49.75 ILS", "Cash", "15.05 ILS"):
        assert label in task.description
    assert "Credit Card" not in task.description and "25.55 ILS" not in task.description
    mixed.reload().status = "Deal Draft"
    mixed.save()
    finalize(mixed)
    assert payment_tasks(mixed) == [task.name]

    multi = agree({2: ("64.00", 2), 3: ("0.00", 1)})
    finalize(multi)
    assert not payment_tasks(multi)

    delayed = agree({3: ("80.00", 1)})
    delayed.reload().status = "Deal Finalized"
    delayed.save()
    delayed.status = "Deal Draft"
    delayed.save()
    run_queued(delayed, flow)
    assert not payment_tasks(delayed)

    def enable_imported_editing(deal):
        frappe.db.set_value("CRM Deal", deal.name, "custom_bitrix_imported", 1)
        return deal.reload()

    def change_cash(deal, amount):
        deal.reload().custom_cash_installment_amount = amount
        deal.save()
        run_queued(deal, update_flow)

    mutable = enable_imported_editing(agree({3: ("80.00", 1)}))
    finalize(mutable)
    task = frappe.get_doc("CRM Task", payment_tasks(mutable)[0])
    original_date = task.due_date
    assert task.title == "Payment Control - 80.00 ILS"
    change_cash(mutable, 95.50)
    assert payment_tasks(mutable) == [task.name]
    assert task.reload().title == "Payment Control - 95.50 ILS" and "95.50 ILS" in task.description
    assert task.due_date == original_date and task.owner == task.assigned_to == owner
    mutable.reload().update({"status": "Deal Draft", "custom_cash_installment_amount": 110}).save()
    finalize(mutable)
    assert task.reload().title == "Payment Control - 110.00 ILS"
    assert task.due_date == original_date
    task.status = "Done"
    task.save()
    change_cash(mutable, 135)
    assert task.reload().status == "Done" and task.title == "Payment Control - 110.00 ILS"

    removable = enable_imported_editing(agree({3: ("50.00", 1)}))
    finalize(removable)
    change_cash(removable, 0)
    assert frappe.db.get_value("CRM Task", payment_tasks(removable)[0], "status") == "Canceled"

    no_task = enable_imported_editing(agree({3: ("40.00", 2)}))
    finalize(no_task)
    no_task.reload().custom_cash_installment_count = 1
    no_task.save()
    run_queued(no_task, update_flow)
    assert not payment_tasks(no_task)
    print("Staging passed: creation, payment changes, re-finalization, due dates, completed tasks, cancellation, and no backfill.")


if __name__ == "__main__":
    site = sys.argv[1]
    if not site.endswith("-staging.local"):
        raise ValueError("Run Payment Control write checks on staging.")
    os.chdir("sites")
    frappe.init(site=site)
    frappe.connect()
    frappe.set_user("Administrator")
    try:
        verify()
    finally:
        frappe.db.rollback()
        frappe.destroy()
