import json
import os
import sys

import frappe
from crm.api.contact import get_linked_deals
from crm.api.doc import get_data
from frappe.automation_engine.actions.base import get_action
from frappe.flow.daemon.client import DaemonClient

from rutv_crm_pipeline.agreements import AGREEMENT, DELIVERY_FIELD, AgreementEmailQueue
from rutv_crm_pipeline import agreements, card_vault
from rutv_crm_pipeline.layouts import get_fields_layout
from rutv_crm_pipeline.customer_fields import PAYMENT_COMMENT_FIELDS
from rutv_crm_pipeline.task_views import get_task_data
from rutv_crm_pipeline.address_links import get_address_links, get_contact_list

os.chdir("sites")
frappe.init(site=sys.argv[1])
frappe.connect()
frappe.set_user("Administrator")
try:
    snapshot = json.loads(sys.argv[2])
    assert frappe.get_meta(AGREEMENT).has_field(DELIVERY_FIELD)
    assert isinstance(frappe.new_doc("Email Queue"), AgreementEmailQueue)
    assert frappe.db.exists("Role", card_vault.ROLE)
    assert {card_vault.TABLE, card_vault.AUDIT} <= set(frappe.db.get_tables(cached=False))
    assert frappe.db.exists("Scheduled Job Type", {
        "method": "rutv_crm_pipeline.card_vault.purge_expired_cards", "stopped": 0,
    })
    card_vault.private_key()
    card_vault.cipher()
    assert frappe.db.get_value("Email Template", agreements.EMAIL_TEMPLATE, ["reference_doctype", "enabled"]) == ("CRM Deal", 1)
    for agreement in frappe.get_all(AGREEMENT, fields=["name", "deal", "custom_pdf_file",
                                                      agreements.COMMUNICATION_FIELD, "custom_agreement_email_queue"]):
        assert frappe.db.get_value("File", agreement.custom_pdf_file, "file_name") == f"{agreement.name}.pdf"
        if agreement.custom_agreement_email_queue and frappe.db.exists("Email Queue", agreement.custom_agreement_email_queue):
            communication = agreement.get(agreements.COMMUNICATION_FIELD)
            assert communication and frappe.db.get_value("Communication", communication, "reference_name") == agreement.deal
    deal_update = frappe.get_hooks("doc_events")["CRM Deal"]["on_update"]
    assert "rutv_crm_pipeline.agreements.issue_on_agreement" in deal_update
    assert not frappe.get_meta(AGREEMENT).has_field("agreement_html")
    assert not frappe.get_meta("CRM Deal").has_field("custom_rutv_finalized_agreement_number")
    assert not frappe.get_meta("CRM Deal").has_field("custom_subscription_end_date")
    assert not frappe.get_meta("CRM Deal").has_field("custom_subscription_term_months")
    assert not frappe.get_all(
        "CRM View Settings", filters={"dt": "CRM Deal"},
        or_filters=[["columns", "like", "%custom_subscription_end_date%"],
                    ["rows", "like", "%custom_subscription_end_date%"],
                    ["columns", "like", "%custom_subscription_term_months%"],
                    ["rows", "like", "%custom_subscription_term_months%"]],
        limit=1,
    )
    for layout in ("Quick Entry", "Data Fields"):
        sections = get_fields_layout("CRM Deal", layout)[0]["sections"]
        for index, definition in enumerate(PAYMENT_COMMENT_FIELDS.values()):
            payment = next(s for s in sections if s["name"] == f"rutv_payment_{index}")
            notes = next(f for c in payment["columns"] for f in c["fields"]
                         if f["fieldname"] == definition["fieldname"])
            assert notes["label"] == "Comments" and notes["fieldtype"] == "Small Text"
            assert not notes.get("description")
            assert notes["rows"] == 1
            assert not notes["read_only"] and not notes.get("disabled")
        section = next(s for s in sections if s["name"] == "rutv_subscription")
        assert any(field["fieldname"] == "custom_rutv_inclusive_end"
                   for column in section["columns"] for field in column["fields"])
        if layout == "Data Fields":
            assert not any(s["label"] == "Related Records" for s in sections)
            assert not any(field["fieldname"] == "expected_closure_date"
                           for s in sections for column in s["columns"] for field in column["fields"])
            comments = next(s for s in sections if s["name"] == "rutv_agreement_comments")
            assert len(comments["columns"]) == 1 and comments["hideBorder"]
            assert comments["columns"][0]["fields"][0]["fieldname"] == "custom_contract_comments"
    assert not frappe.db.exists("Print Format", "RuTV Agreement PDF")
    assert not frappe.db.exists("Print Format", "RuTV Service Agreement")
    assert get_action("RuTVSyncRenewalCallback")
    for title in ("Create renewal callback at finalization", "Sync renewal callback", "Notify new Lead Owner"):
        assert frappe.db.exists("Automation Flow", {"title": "RuTV | " + title, "enabled": 1})
    for title in ("Schedule in-person meeting", "Sync scheduled meeting", "Investigate and reschedule meeting",
                  "Notify subscription calculation failure", "Notify first assigned Lead Owner",
                  "Create subscription renewal callback", "Normalize and match new Lead"):
        assert not frappe.db.exists("Automation Flow", {"title": "RuTV | " + title, "enabled": 1})
    for dt, count in snapshot["records"].items():
        assert frappe.db.count(dt) == count, dt
    events = frappe.get_hooks("doc_events")
    assert "rutv_crm_pipeline.owners.default_entity_owner" in events["CRM Lead"]["before_validate"]
    assert "rutv_crm_pipeline.owners.default_task_assignee" in events["CRM Task"]["before_validate"]
    trial = frappe.get_doc("Automation Flow", {"title": "RuTV | Trial result"})
    assert "doc.deal_owner or doc.owner or frappe.session.user" in trial.actions[0].params
    assert frappe.db.get_value("Series", "RUTV-", "current", order_by=None) == snapshot["agreement_series"]
    task_list = get_task_data(filters={}, order_by="modified desc", view={"view_type": "list"})
    assert any(column["key"] == "reference_docname" and column["label"] == "Related Deal"
               for column in task_list["columns"])
    for task in task_list["data"]:
        if task.get("reference_doctype") == "CRM Deal" and task.get("reference_docname"):
            deal = frappe.db.get_value("CRM Deal", task["reference_docname"], ["name", "lead_name"], as_dict=True)
            assert task.get("related_deal_name") == (deal.lead_name or deal.name if deal else None)
    defaults = frappe.new_doc("CRM Deal").default_list_data()
    assert defaults["columns"][0]["key"] == "lead_name"
    deal_list = get_data("CRM Deal", {}, "modified desc", view={"view_type": "list"})
    assert deal_list["columns"][0]["key"] == "lead_name"
    for deal in deal_list["data"]:
        assert deal["lead_name"] == frappe.db.get_value("CRM Deal", deal["name"], "lead_name")
    contact_sections = {section["name"]: section for section in get_fields_layout("Contact", "Data Fields")[0]["sections"]}
    second_column = contact_sections["person_section"]["columns"][1]["fields"]
    assert [field["fieldname"] for field in second_column][-2:] == ["phone", "custom_identity_document_number"]
    assert second_column[-1]["reqd"]
    channels = contact_sections["rutv_contact_channels"]["columns"]
    assert len(channels) == 1
    assert [field["fieldname"] for field in channels[0]["fields"]] == ["phone_nos", "email_ids"]
    contact = frappe.db.get_value("CRM Contacts", {"parenttype": "CRM Deal", "is_primary": 1}, "contact")
    if contact:
        linked_deals = get_linked_deals(contact)
        assert linked_deals
        for deal in linked_deals:
            assert deal["lead_name"] == frappe.db.get_value("CRM Deal", deal["name"], "lead_name")
    address = frappe.db.get_value("Address", {"city": ["is", "set"]}, ["name", "city"], as_dict=True)
    if address:
        selected = get_address_links(selected=address.name)["selected"]
        assert selected["value"] == address.name and address.city.strip() in selected["label"]
        if frappe.db.exists("Contact", {"address": address.name}):
            contacts = get_contact_list(
                filters={"address": address.name}, order_by="modified desc",
                columns=[{"label": "Address", "type": "Link", "key": "address"}],
                rows=["name"], view={"view_type": "list"},
            )["data"]
            assert contacts and all(
                row["address"] == address.name and row["address_label"] == selected["label"] for row in contacts
            )
    with DaemonClient.for_site() as client:
        assert client.healthz()["ok"]
    print("Verified Contact list addresses, Contact layout, intact CRM records and numbering, and Flow Server.")
finally:
    frappe.destroy()
