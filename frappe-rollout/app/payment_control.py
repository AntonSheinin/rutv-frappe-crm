from decimal import Decimal
from html import escape

import frappe
from frappe import _
from frappe.automation_engine.actions.base import AutomationAction, AutomationParamError
from frappe.utils import cint, fmt_money, getdate

from rutv_crm_pipeline.customer_fields import INSTALLMENT_METHODS, PAYMENT_METHOD_NAMES
from rutv_crm_pipeline.owners import responsible_owner


class CreatePaymentControl(AutomationAction):
    action_type = "RuTVCreatePaymentControl"
    label = "Sync RuTV Payment Control task"
    description = "Create or update a To Do task for the finalized Deal's single payments."
    applicable_doctypes = ["CRM Deal"]
    params_schema = [{"fieldname": "update_existing_only", "label": "Update existing task only", "fieldtype": "Check"}]

    def validate(self, params, doctype):
        if doctype != "CRM Deal":
            raise AutomationParamError(_("This action requires a Deal."), fieldname="target")

    def execute(self, doc, params, context):
        if not doc or doc.doctype != "CRM Deal":
            frappe.throw(_("This action requires a Deal."))
        deal = frappe.get_doc("CRM Deal", doc.name, for_update=True)
        if deal.status != "Deal Finalized":
            return

        key = f"{deal.name}:payment-control"
        task_name = frappe.db.get_value("CRM Task", {"custom_rutv_task_key": key}, "name")
        task = frappe.get_doc("CRM Task", task_name, for_update=True) if task_name else None
        if task and task.status != "Todo":
            return
        if not task and cint(params.get("update_existing_only")):
            return

        payments = []
        for kind, (enabled, amount_field, count, _total_field) in zip(PAYMENT_METHOD_NAMES, INSTALLMENT_METHODS, strict=True):
            if not cint(deal.get(enabled)) or cint(deal.get(count)) != 1:
                continue
            amount = Decimal(str(deal.get(amount_field) or 0))
            if amount > 0:
                payments.append((kind, amount))
        if not payments:
            if task:
                task.status = "Canceled"
                task.save(ignore_permissions=True)
                return _("Payment Control task canceled because no single payments remain.")
            return

        def money(amount):
            return f"{fmt_money(amount, precision=2)} ILS"

        total = sum(amount for _, amount in payments)
        rows = "".join(f"<tr><td>{escape(kind)}</td><td>{escape(money(amount))}</td></tr>"
                       for kind, amount in payments)
        title = f"Payment Control - {money(total)}"
        description = f"<table><thead><tr><th>Payment kind</th><th>Amount</th></tr></thead><tbody>{rows}</tbody></table>"
        if task:
            if task.title == title and task.description == description:
                return
            task.update({"title": title, "description": description}).save(ignore_permissions=True)
            return _("Payment Control task updated.")

        owner = responsible_owner(deal)
        today = getdate()
        task = frappe.new_doc(
            "CRM Task",
            title=title,
            description=description,
            status="Todo",
            all_day=1,
            start_date=today,
            due_date=today,
            assigned_to=owner,
            reference_doctype="CRM Deal",
            reference_docname=deal.name,
            custom_rutv_task_key=key,
        ).insert(ignore_permissions=True)
        values = {"owner": owner}
        created_on = getdate(task.creation)
        if created_on != today:
            values.update(start_date=created_on, due_date=created_on)
        task.db_set(values, update_modified=False)
        return _("Payment Control task created.")
