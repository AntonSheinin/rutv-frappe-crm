import json
import os
import sys
from pathlib import Path

import frappe

from rutv_crm_pipeline import setup


FLOW = "Automation Flow"
RETIRED_STATUS = "Meeting Scheduled"
HISTORICAL_STATUS = "Meeting Did Not Take Place"
RETIRED_FLOWS = {
    "RuTV | Investigate and reschedule meeting",
    "RuTV | Notify subscription calculation failure",
    "RuTV | Notify first assigned Lead Owner",
    "RuTV | Sync scheduled meeting",
}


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
    site, filename = sys.argv[1:]
    definition = json.loads(Path(filename).read_text(encoding="utf-8"))
    os.chdir("sites")
    frappe.init(site=site)
    frappe.connect()
    frappe.set_user("Administrator")
    try:
        verify(definition)
        print(f"Deal automation verification passed on {site}.")
    finally:
        frappe.destroy()
