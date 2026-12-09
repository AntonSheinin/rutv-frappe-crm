import json
import os
import sys
from pathlib import Path

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.model.delete_doc import get_dynamic_linked_docs, get_linked_docs

from rutv_crm_pipeline import setup
from rutv_crm_pipeline.automation import CALLBACK_END


FLOW = "Automation Flow"
QUEUE = "Automation Trigger Queue"
RETIRED_STATUS = "Meeting Scheduled"
HISTORICAL_STATUS = "Meeting Did Not Take Place"
RETIRED_FLOWS = {
    "RuTV | Investigate and reschedule meeting",
    "RuTV | Notify subscription calculation failure",
    "RuTV | Notify first assigned Lead Owner",
    "RuTV | Sync scheduled meeting",
}
UPDATED_FLOWS = {"RuTV | Create renewal callback at finalization", "RuTV | Sync renewal callback",
                 "RuTV | Notify new Lead Owner"}


def check_cutover():
    if frappe.db.exists("CRM Deal", {"status": RETIRED_STATUS}):
        raise RuntimeError(f"A Deal still uses {RETIRED_STATUS}.")
    if frappe.db.exists("CRM Deal", {"custom_rutv_date_issue": ["is", "set"]}):
        raise RuntimeError("A Deal has a Subscription Input Issue. Review its source before retiring the flow.")
    names = frappe.get_all(FLOW, filters={"title": ["in", sorted(RETIRED_FLOWS | UPDATED_FLOWS)]}, pluck="name")
    if names and frappe.db.exists(QUEUE, {"automation": ["in", names], "status": ["in", ["Pending", "Scheduled", "Running"]]}):
        raise RuntimeError("An affected automation has queued work.")


def prepare_schema(definition):
    field = next(row for row in definition["fields"] if row["fieldname"] == CALLBACK_END)
    create_custom_fields({"CRM Task": [{k: v for k, v in field.items() if k not in ("doctype", "dt")}]}, update=True)
    frappe.db.sql(
        """
        UPDATE `tabCRM Task` task
        INNER JOIN `tabCRM Deal` deal ON deal.name = task.reference_docname
        SET task.custom_rutv_callback_end = deal.custom_rutv_inclusive_end
        WHERE task.reference_doctype = 'CRM Deal'
          AND task.custom_rutv_task_key = CONCAT(deal.name, ':renewal-callback')
          AND task.custom_rutv_callback_end IS NULL
          AND deal.custom_rutv_inclusive_end IS NOT NULL
        """
    )
    frappe.db.commit()


def retire_flow(name):
    doc = frappe.get_doc(FLOW, name, for_update=True)
    if any(link["reference_doctype"] not in {"Automation Run", QUEUE} for link in get_linked_docs(doc)):
        raise RuntimeError(f"{doc.title} has an unexpected dependency.")
    if get_dynamic_linked_docs(doc):
        raise RuntimeError(f"{doc.title} has an unexpected dynamic dependency.")
    # Keep historical Automation Run rows and archive the definition for recovery.
    frappe.db.set_value(FLOW, name, "enabled", 0)
    frappe.delete_doc(FLOW, name, force=True)


def update_configuration(definition):
    check_cutover()
    for flow in definition["flows"]:
        if flow["title"] in UPDATED_FLOWS:
            name = frappe.db.get_value(FLOW, {"title": flow["title"]}, "name")
            setup.upsert(FLOW, name, dict(flow, enabled=1))
    for name in frappe.get_all(FLOW, filters={"title": ["in", sorted(RETIRED_FLOWS)]}, pluck="name"):
        retire_flow(name)

    setup.upsert("CRM Form Script", setup.SCRIPT_NAME, {
        "dt": setup.DEAL, "view": "Form", "enabled": 1, "script": setup.form_script(),
    })
    for row in frappe.get_all("CRM View Settings", filters={"dt": setup.DEAL, "type": "kanban"},
                              fields=["name", "kanban_columns"]):
        if not row.kanban_columns:
            continue
        columns = json.loads(row.kanban_columns)
        remaining = [column for column in columns if column["name"] not in {RETIRED_STATUS, HISTORICAL_STATUS}]
        if remaining != columns:
            frappe.db.set_value("CRM View Settings", row.name, "kanban_columns", json.dumps(remaining))
    frappe.delete_doc(setup.DEAL_STATUS, RETIRED_STATUS)
    verify(definition)
    frappe.db.commit()
    frappe.clear_cache(doctype=setup.DEAL)
    frappe.clear_cache(doctype=setup.DEAL_STATUS)


def verify(definition):
    if frappe.db.exists(setup.DEAL_STATUS, RETIRED_STATUS) or not frappe.db.exists(setup.DEAL_STATUS, HISTORICAL_STATUS):
        raise RuntimeError("Unexpected meeting status configuration.")
    expected = {flow["title"] for flow in definition["flows"]}
    actual = set(frappe.get_all(FLOW, filters={"enabled": 1}, pluck="title"))
    if not expected <= actual or actual & RETIRED_FLOWS:
        raise RuntimeError("Unexpected enabled automation configuration.")
    for row in frappe.get_all("CRM View Settings", filters={"dt": setup.DEAL, "type": "kanban"},
                              pluck="kanban_columns"):
        if {item["name"] for item in json.loads(row or "[]")} & {RETIRED_STATUS, HISTORICAL_STATUS}:
            raise RuntimeError("A Deal board still contains a retired stage.")


if __name__ == "__main__":
    site, command, filename = sys.argv[1:]
    definition = json.loads(Path(filename).read_text(encoding="utf-8"))
    os.chdir("sites")
    frappe.init(site=site)
    frappe.connect()
    frappe.set_user("Administrator")
    try:
        if command == "apply":
            frappe.clear_cache()
            check_cutover()
            prepare_schema(definition)
            update_configuration(definition)
        elif command == "verify":
            verify(definition)
        else:
            raise ValueError(f"Unknown command {command}")
        print(f"{command} succeeded for {site}")
    except Exception:
        frappe.db.rollback()
        raise
    finally:
        frappe.destroy()
