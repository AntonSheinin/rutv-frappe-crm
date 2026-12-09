"""Verify an imported renewal and its protected card in a rolled-back transaction."""

import json
import os
import sys

import frappe
from frappe.automation_engine.dispatch import matches_rule
from frappe.utils import add_days, getdate
from werkzeug.datastructures import Headers

from imported_renewal_apply import include_imported
from rutv_crm_pipeline import card_vault, deals, legacy_deals
from rutv_crm_pipeline.automation import SyncRenewalCallback
from rutv_crm_pipeline.customer_fields import INSTALLMENT_METHODS, PAYMENT_COMMENT_FIELDS


def run(expect_live_flows):
    samples = frappe.db.sql("""
        SELECT d.name FROM `tabCRM Deal` d
        JOIN `rutv_protected_card` c ON c.deal=d.name
        WHERE d.custom_bitrix_imported=1 AND d.contact IS NOT NULL AND d.contact <> ''
          AND EXISTS (SELECT 1 FROM `tabCRM Products` p WHERE p.parent=d.name)
          AND EXISTS (SELECT 1 FROM `tabRuTV Payment Entry` p WHERE p.parent=d.name AND p.parentfield='custom_payments'
                      AND COALESCE(p.paid_to,'')<>'')
          AND NOT EXISTS (SELECT 1 FROM `tabCRM Deal` r WHERE r.custom_rutv_renewal_source=d.name)
        ORDER BY d.name LIMIT 1
    """, pluck=True)
    name = samples[0]
    earlier_end = add_days(getdate(), -2)
    terms = {}
    for index, (enabled, amount, count, _) in enumerate(INSTALLMENT_METHODS, 1):
        terms.update({enabled: 1, amount: index * 10, count: index,
                      PAYMENT_COMMENT_FIELDS[enabled]["fieldname"]: f"Renewal test method {index}"})
    frappe.db.set_value("CRM Deal", name, {"custom_rutv_inclusive_end": earlier_end,
                                          "status": "Deal Ended", **terms})
    source = frappe.get_doc("CRM Deal", name)
    frappe.db.set_value("CRM Products", source.products[0].name, "product_name", "Imported renewal test product")
    card_vault.save_protected_card(name, "4111111111111111", 202001, "renewal_test")
    source.reload()
    source_payment_count = len(source.custom_payments)
    source_recipients = [row.paid_to for row in source.custom_payments]
    assert source_payment_count and any(source_recipients)
    original_number = source.custom_contract_number
    assert not legacy_deals.editable(source)
    assert legacy_deals.deal_policy(name)["can_change_status"]
    source.append("custom_payments", {"amount": 1})
    try:
        source.save()
    except frappe.ValidationError:
        frappe.clear_messages()
    else:
        raise AssertionError("Historical payment editing was allowed")

    source.reload()
    source.status = "Deal Finalized"
    source.save()
    callback_flow = frappe.get_doc("Automation Flow", {"title": "RuTV | Create renewal callback at finalization"})
    assert matches_rule(callback_flow, source)
    SyncRenewalCallback().execute(source, {"from_finalization": True}, {})
    callback = frappe.db.get_value("CRM Deal", name, "custom_rutv_callback")
    assert frappe.db.get_value("CRM Task", callback, "status") == "Todo"
    if expect_live_flows:
        assert frappe.db.exists("Automation Trigger Queue", {"automation": callback_flow.name, "ref_name": name})

    source = frappe.get_doc("CRM Deal", name)
    source.status = "Deal Ended"
    source.save()
    disconnect = frappe.get_doc("Automation Flow", {"title": "RuTV | Disconnect ended service"})
    disconnect.condition = include_imported(disconnect.condition)
    assert matches_rule(disconnect, source)
    if expect_live_flows:
        assert frappe.db.exists("Automation Trigger Queue", {"automation": disconnect.name, "ref_name": name})

    source = frappe.get_doc("CRM Deal", name)
    source.status = "Contract Renewed"
    source.save()
    assert source.status == "Contract Renewed" and source.custom_contract_number == original_number
    assert len(source.custom_payments) == source_payment_count
    assert [row.paid_to for row in source.custom_payments] == source_recipients
    SyncRenewalCallback().execute(source, {}, {})
    assert frappe.db.get_value("CRM Task", callback, "status") == "Canceled"
    renewal = frappe.get_doc("CRM Deal", deals.renewal_defaults(name)["renewal_deal"])
    assert renewal.status == "New" and renewal.custom_deal_type == "Contract Renewal"
    assert renewal.custom_rutv_renewal_source == name and renewal.contact == source.contact
    assert renewal.custom_subscription_start_date == add_days(earlier_end, 1)
    assert renewal.products[0].product_name == "Imported renewal test product" and not renewal.products[0].product_code
    assert len(renewal.products) == len(source.products)
    assert not renewal.custom_payments
    assert renewal.custom_outstanding_balance == renewal.deal_value
    assert all(renewal.get(field) == value for field, value in terms.items())
    assert not renewal.custom_contract_number and not renewal.custom_rutv_latest_agreement
    assert not renewal.custom_bitrix_imported

    source_card = card_vault.record(name, for_reveal=True)
    renewed_card = card_vault.record(renewal.name, for_reveal=True)
    assert renewed_card.ciphertext != source_card.ciphertext and renewed_card.expiry == source_card.expiry
    assert card_vault.open_card(renewal.name, renewed_card) == card_vault.open_card(name, source_card)
    assert not card_vault.describe(name)["can_reveal"]
    card_info = card_vault.describe(renewal.name)
    assert card_info["can_reveal"] and card_info["expired"]
    card_vault.purge_expired_cards()
    assert card_vault.record(renewal.name)

    renewal.custom_credit_card_installment_amount += 5
    renewal.save()
    assert renewal.reload().custom_credit_card_installment_amount == terms["custom_credit_card_installment_amount"] + 5
    try:
        renewal.status = "Deal Agreed"
        renewal.save()
    except frappe.ValidationError as error:
        assert "Subscription Months" in str(error)
        frappe.clear_messages()
    else:
        raise AssertionError("An incomplete renewal was allowed to issue an agreement")

    assert deals.create({"contact": source.contact, "custom_rutv_renewal_source": name}) == renewal.name
    assert frappe.db.count("CRM Deal", {"custom_rutv_renewal_source": name}) == 1

    print(json.dumps({"historical_status_saved": True, "historical_payments_read_only": True,
                      "renewal_payments_and_recipients_start_empty": True,
                      "renewal_and_protected_card_verified": True, "terms_and_comments_verified": 4,
                      "renewal_callback_created_and_canceled": True,
                      "live_workflow_queue_verified": expect_live_flows}))


if __name__ == "__main__":
    os.chdir("sites")
    frappe.init(site="crm.rutv.co.il")
    frappe.connect()
    frappe.conf.developer_mode = True
    frappe.set_user("info@rutv.co.il")
    frappe.local.response_headers = Headers()
    try:
        run("--live-flows" in sys.argv)
    finally:
        frappe.db.rollback()
        frappe.destroy()
