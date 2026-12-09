import frappe
from frappe import _
from crm.api.doc import get_data


@frappe.whitelist()
def get_task_data(**params):
    params["doctype"] = "CRM Task"
    result = frappe.call(get_data, **params)
    if result["view_type"] not in (None, "list"):
        return result

    column = next((column for column in result["columns"] if column["key"] == "reference_docname"), None)
    if column is None:
        column = {"key": "reference_docname", "type": "Dynamic Link", "width": "18rem"}
        result["columns"].insert(1, column)
    column["label"] = _("Related Deal")

    tasks = result["data"]
    reference_fields = ("reference_doctype", "reference_docname")
    if tasks and any(field not in tasks[0] for field in reference_fields):
        references = frappe.get_list(
            "CRM Task",
            filters={"name": ["in", [task["name"] for task in tasks]]},
            fields=["name", *reference_fields],
            page_length=len(tasks),
        )
        references_by_task = {reference.name: reference for reference in references}
        for task in tasks:
            reference = references_by_task.get(task["name"], {})
            task.update({field: reference.get(field) for field in reference_fields})
    result["rows"].extend(field for field in reference_fields if field not in result["rows"])

    deal_ids = {
        task["reference_docname"]
        for task in tasks
        if task.get("reference_doctype") == "CRM Deal" and task.get("reference_docname")
    }
    if deal_ids and frappe.has_permission("CRM Deal", "read"):
        deals = frappe.get_list(
            "CRM Deal",
            filters={"name": ["in", sorted(deal_ids)]},
            fields=["name", "lead_name"],
            page_length=len(deal_ids),
        )
        titles = {deal.name: deal.lead_name or deal.name for deal in deals}
        for task in tasks:
            if task.get("reference_doctype") == "CRM Deal":
                task["related_deal_name"] = titles.get(task.get("reference_docname"))

    return result
