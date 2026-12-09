import frappe
from frappe import _
from frappe.automation_engine.actions.base import AutomationAction, AutomationParamError
from frappe.utils import add_days, cint, get_datetime, getdate, nowdate

from rutv_crm_pipeline.owners import responsible_owner

DEAL = "CRM Deal"
OPEN_CALLBACK = {"Backlog", "Todo", "In Progress"}
CALLBACK_END = "custom_rutv_callback_end"


class SyncRenewalCallback(AutomationAction):
    action_type = "RuTVSyncRenewalCallback"
    label = "Sync RuTV Renewal Callback"
    description = "Maintain the renewal callback and allow creation only from finalization."
    applicable_doctypes = [DEAL]
    params_schema = [{"fieldname": "from_finalization", "label": "From finalization", "fieldtype": "Check"}]

    def validate(self, params, doctype):
        if doctype != DEAL:
            raise AutomationParamError(_("This action requires a Deal."), fieldname="target")

    def execute(self, doc, params, context):
        if not doc or doc.doctype != DEAL:
            frappe.throw(_("This action requires a Deal."))
        deal = frappe.get_doc(DEAL, doc.name, for_update=True)
        key = f"{deal.name}:renewal-callback"
        name = frappe.db.get_value("CRM Task", {
            "custom_rutv_task_key": key, "reference_doctype": DEAL, "reference_docname": deal.name,
        }, "name")
        callback = frappe.get_doc("CRM Task", name, for_update=True) if name else None
        if deal.status != "Deal Finalized" or not deal.custom_rutv_inclusive_end:
            if callback and callback.status in OPEN_CALLBACK:
                callback.update({"status": "Canceled"}).save(ignore_permissions=True)
            return

        from_finalization = bool(cint(params.get("from_finalization")))
        if not callback:
            if not from_finalization:
                return
            callback = frappe.new_doc("CRM Task", custom_rutv_task_key=key, status="Todo",
                                      priority="Medium", reference_doctype=DEAL,
                                      reference_docname=deal.name)
        elif callback.status == "Done" or (callback.status == "Canceled" and not from_finalization):
            return

        end = getdate(deal.custom_rutv_inclusive_end)
        values = {"assigned_to": deal.custom_rutv_callback_owner or responsible_owner(deal)}
        scheduled_end = callback.get(CALLBACK_END)
        if callback.is_new() or callback.status == "Canceled" or not scheduled_end or getdate(scheduled_end) != end:
            today = getdate(nowdate())
            due = add_days(end, -6)
            values.update(
                title="Overdue renewal follow-up" if due < today else "Subscription renewal callback",
                start_date=max(today, add_days(end, -7)),
                due_date=get_datetime(f"{max(today, due)} 17:00:00"),
            )
            values[CALLBACK_END] = end
        if callback.status == "Canceled":
            values["status"] = "Todo"
        if callback.is_new() or any(callback.get(field) != value for field, value in values.items()):
            callback.update(values).save(ignore_permissions=True)
        if deal.custom_rutv_callback != callback.name:
            frappe.db.set_value(DEAL, deal.name, "custom_rutv_callback", callback.name)
        return _("Renewal callback synchronized.")
