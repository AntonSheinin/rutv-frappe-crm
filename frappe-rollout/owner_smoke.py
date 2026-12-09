import json
import os

import frappe
from frappe.automation_engine.dispatch import matches_rule

from rutv_crm_pipeline import deals
from rutv_crm_pipeline.automation import SyncRenewalCallback

os.chdir("sites")
frappe.init(site="rollout-r37.local")
frappe.connect()
frappe.set_user("Administrator")

try:
    staff = frappe.get_doc({
        "doctype": "User", "email": "rutv-owner-qa@example.invalid", "first_name": "Owner Test",
        "send_welcome_email": 0, "roles": [{"role": "Sales User"}],
    }).insert().name
    product = frappe.get_doc({
        "doctype": "CRM Product", "product_code": "OWNER-QA", "product_name": "Owner QA",
        "custom_rutv_subscription_months": 12,
    }).insert()
    frappe.set_user(staff)
    lead = frappe.get_doc({"doctype": "CRM Lead", "first_name": "Owner QA", "status": "New"}).insert()
    assert lead.lead_owner == lead.owner == staff
    contact = frappe.get_doc({
        "doctype": "Contact", "first_name": "Owner", "last_name": "Tester",
        "custom_identity_document_number": "123456789",
        "phone_nos": [{"phone": "+972500000017", "is_primary_mobile_no": 1}],
    }).insert()
    assert contact.owner == staff
    assert frappe.get_doc({"doctype": "CRM Task", "title": "Unlinked QA", "status": "Todo"}).insert().assigned_to == staff
    args = {"contact": contact.name,
            "products": [{"product_code": product.name, "product_name": product.product_name, "qty": 1, "rate": 250}],
            "custom_cash_payment": 1, "custom_cash_installment_count": 1, "custom_cash_installment_amount": 250}
    default = frappe.get_doc("CRM Deal", deals.create(args))
    assert default.owner == default.deal_owner == staff

    frappe.set_user("Administrator")
    converted = frappe.get_doc("CRM Deal", deals.create(args, lead=lead.name))
    assert converted.deal_owner == staff
    for source, name in (("CRM Deal", converted.name), ("CRM Lead", lead.name), ("Contact", contact.name)):
        task = frappe.get_doc({"doctype": "CRM Task", "title": "Linked QA", "status": "Todo",
                               "reference_doctype": source, "reference_docname": name}).insert()
        assert task.assigned_to == staff
    selected = frappe.get_doc({"doctype": "CRM Task", "title": "Explicit QA", "status": "Todo",
                              "reference_doctype": "CRM Deal", "reference_docname": converted.name,
                              "assigned_to": "Administrator"}).insert()
    assert selected.assigned_to == "Administrator"

    # Reproduce a source with a standard owner but no custom deal owner.
    frappe.db.set_value("CRM Deal", default.name, "deal_owner", None)
    default.reload().status = "On Trial"
    default.save()
    flow = frappe.get_doc("Automation Flow", {"title": "RuTV | Trial result"})
    assert matches_rule(flow, default)
    params = json.loads(flow.actions[0].params)
    assert frappe.render_template(params["values"]["assigned_to"], {"doc": default}) == staff

    default.custom_subscription_start_date = "2030-01-01"
    default.status = "Deal Agreed"
    default.save()
    default.status = "Deal Finalized"
    default.save()
    SyncRenewalCallback().execute(default, {"from_finalization": True}, {})
    assert frappe.db.get_value("CRM Task", default.reload().custom_rutv_callback, "assigned_to") == staff
    default.update({"custom_rutv_callback_owner": "Administrator"}).save()
    SyncRenewalCallback().execute(default, {}, {})
    assert frappe.db.get_value("CRM Task", default.reload().custom_rutv_callback, "assigned_to") == "Administrator"

    default.status = "Contract Renewed"
    default.save()
    renewed = deals.renewal_defaults(default.name)["renewal_deal"]
    assert frappe.db.get_value("CRM Deal", renewed, "deal_owner") == staff
    print("Verified logged staff, source owners, automatic task owners, and explicit callback overrides.")
finally:
    frappe.db.rollback()
    frappe.destroy()
