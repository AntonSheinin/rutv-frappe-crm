import json

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

from rutv_crm_pipeline.pipeline import (
    DEAL_TYPE_FIELD, DEAL_TYPES, PIPELINE_FIELD, PIPELINES, STAGES,
)

SCRIPT_NAME = "RuTV Deal Pipeline Stages"
DEAL = "CRM Deal"
DEAL_STATUS = "CRM Deal Status"
LEAD_STATUS = "CRM Lead Status"


def apply():
    """Upsert the settings owned by this app without touching native scripts."""
    create_custom_fields({
        DEAL: [
            dict(fieldname=PIPELINE_FIELD, label="Pipeline", fieldtype="Select", insert_after="status",
                 options="\n" + "\n".join(PIPELINES), reqd=1, in_standard_filter=1, default="Phone Sales"),
            dict(fieldname=DEAL_TYPE_FIELD, label="Deal Type", fieldtype="Select", insert_after=PIPELINE_FIELD,
                 options="\n" + "\n".join(DEAL_TYPES), reqd=1, in_standard_filter=1, default="New Sale"),
        ],
    }, update=True)

    for status, (kind, color, position) in STAGES.items():
        upsert(DEAL_STATUS, status, {
            "deal_status": status, "type": kind, "color": color, "position": position,
            "probability": 100 if kind == "Won" else 0,
        })

    for status, kind, color, position in (
        ("In Progress", "Ongoing", "yellow", 2),
        ("Lead Processing Ended", "Lost", "red", 8),
    ):
        upsert(LEAD_STATUS, status, {
            "lead_status": status, "type": kind, "color": color, "position": position,
        })

    upsert("CRM Form Script", SCRIPT_NAME, {
        "dt": DEAL, "view": "Form", "enabled": 1, "script": form_script(),
    })

    for pipeline, stages in PIPELINES.items():
        matches = frappe.get_all(
            "CRM View Settings", filters={"dt": DEAL, "type": "kanban", "label": pipeline}, pluck="name",
        )
        if len(matches) > 1:
            frappe.throw(f"More than one saved view already uses the name {pipeline}.")
        upsert("CRM View Settings", matches[0] if matches else None, {
            "dt": DEAL,
            "type": "kanban",
            "label": pipeline,
            "route_name": "Deals",
            "public": 1,
            "user": "",
            "pinned": 0,
            "filters": json.dumps({PIPELINE_FIELD: pipeline}),
            "order_by": "modified desc",
            "column_field": "status",
            "title_field": "lead_name",
            "kanban_columns": json.dumps([{"name": status, "color": STAGES[status][1]} for status in stages]),
            "kanban_fields": json.dumps([DEAL_TYPE_FIELD, "email", "mobile_no"]),
            "rows": json.dumps(["name", "lead_name", "status", PIPELINE_FIELD, DEAL_TYPE_FIELD, "email", "mobile_no"]),
        })

    frappe.clear_cache(doctype=DEAL)
    frappe.clear_cache(doctype=DEAL_STATUS)
    frappe.clear_cache(doctype=LEAD_STATUS)
    return {
        "deal_statuses": len(STAGES),
        "new_lead_statuses": 2,
        "pipeline_columns": {pipeline: len(stages) for pipeline, stages in PIPELINES.items()},
    }


def upsert(doctype, name, values):
    if name and frappe.db.exists(doctype, name):
        doc = frappe.get_doc(doctype, name)
        if not any(doc.get(field) != value for field, value in values.items()):
            return
        doc.update(values)
        doc.save()
        return
    doc = frappe.get_doc({"doctype": doctype, **values})
    if name:
        doc.name = name
    doc.insert(set_name=name)


def form_script():
    stages = json.dumps(PIPELINES, ensure_ascii=False)
    return f"""class CRMDeal {{
  onLoad() {{
    this.applyPipelineStages()
  }}

  custom_sales_pipeline() {{
    this.applyPipelineStages()
  }}

  applyPipelineStages() {{
    const pipelines = {stages}
    this.statuses = pipelines[this.doc.custom_sales_pipeline] || ['New']
  }}
}}
"""
