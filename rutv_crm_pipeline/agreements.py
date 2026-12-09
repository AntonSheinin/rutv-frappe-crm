import os
from email import policy
from email.parser import Parser
from io import BytesIO
from pathlib import Path

import frappe
from pypdf import PaperSize, PdfReader, PdfWriter, Transformation
from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.permissions import has_permission
from frappe.email.doctype.email_account.email_account import EmailAccount
from frappe.utils.pdf import get_pdf

from rutv_crm_pipeline.pipeline import AGREEMENT_STAGE
from rutv_crm_pipeline.setup import upsert

DEAL = "CRM Deal"
AGREEMENT = "RuTV Agreement"
NUMBER_FIELD = "custom_contract_number"
STORED_FIELDS = (NUMBER_FIELD, "custom_rutv_latest_agreement", "custom_rutv_agreement_pdf")
FILES = Path(__file__).with_name("agreement_files")
SCRIPT = "RuTV Deal Agreement"
QUEUE_FIELD = "custom_agreement_email_queue"
DELIVERY_FIELD = "custom_agreement_delivery_status"
QUEUE_FAILED = "Queueing Failed"
EMAIL_TEMPLATE = "RuTV Agreement Email"
COMMUNICATION_FIELD = "custom_agreement_communication"
EMAIL_SUBJECT = "Договор RuTV {{ custom_contract_number }}"
EMAIL_BODY = (
    '{% set customer_first_name = frappe.db.get_value("RuTV Agreement", custom_contract_number, "first_name") %}'
    '<p>{% if customer_first_name %}{{ customer_first_name | e }}, здравствуйте.'
    '{% else %}Здравствуйте.{% endif %}</p>'
    '<p>В приложении копия договора {{ custom_contract_number | e }}.</p>'
    '<p>С уважением,<br>RuTV</p>'
)


def has_agreement_permission(doc, ptype, user=None):
    if ptype in ("read", "select", "print", "export", "share"):
        return bool(doc.deal and has_permission(DEAL, "read", doc.deal, user=user, print_logs=False))
    return False


def agreement_query(user=None, doctype=None):
    user = user or frappe.session.user
    if not has_permission(DEAL, "read", user=user, print_logs=False):
        return "1=0"
    deals = frappe.get_list(DEAL, fields=["name"], user=user, order_by=None, run=False)
    return f"`tabRuTV Agreement`.`deal` IN ({deals.get_sql()})"


def validate_agreement_number(doc, method=None):
    before = doc.get_doc_before_save()
    if any((doc.get(field) or "") != ((before.get(field) or "") if before else "")
           for field in STORED_FIELDS):
        frappe.throw(_("Agreement details are assigned when the deal moves to Deal Agreed."))


def issue_on_agreement(doc, method=None):
    if doc.status != AGREEMENT_STAGE or not doc.has_value_changed("status"):
        return
    if doc.get("custom_bitrix_imported") and (
        doc.custom_contract_number or not doc.custom_subscription_start_date
        or not doc.custom_rutv_inclusive_end or not doc.products
        or not any(row.contact for row in doc.contacts if row.is_primary)
    ):
        return
    if frappe.db.exists(AGREEMENT, {"deal": doc.name}):
        return

    primary = next((row.contact for row in doc.contacts if row.is_primary), None)
    if not primary:
        frappe.throw(_("Select a primary Contact before moving the deal to Deal Agreed."))
    contact = frappe.get_doc("Contact", primary)
    agreement = frappe.get_doc({
        "doctype": AGREEMENT, "deal": doc.name, "contact": primary,
        "issue_stage": AGREEMENT_STAGE, "issue_key": doc.name,
        "first_name": contact.first_name, "last_name": contact.last_name,
        "pdf_contact": contact.full_name, "custom_agreement_email": contact.email_id,
    }).insert(ignore_permissions=True)
    doc.custom_contract_number = agreement.name
    address = frappe.get_doc("Address", contact.address) if contact.address else {}
    content = render_agreement(doc, contact, address)
    filename = f"{agreement.name}.pdf"
    file = frappe.get_doc({
        "doctype": "File", "file_name": filename, "content": content, "is_private": 1,
        "attached_to_doctype": DEAL, "attached_to_name": doc.name,
        "attached_to_field": "custom_rutv_agreement_pdf",
    }).insert(ignore_permissions=True)
    if file.file_name != filename:
        frappe.throw(_("A private file with this agreement number already exists."))
    frappe.db.set_value(AGREEMENT, agreement.name, "custom_pdf_file", file.name)
    agreement.custom_pdf_file = file.name
    values = dict(zip(STORED_FIELDS, (agreement.name, agreement.name, file.file_url)))
    values["lead_name"] = agreement_title(agreement)
    frappe.db.set_value(DEAL, doc.name, values, update_modified=False)
    doc.update(values)
    if agreement.custom_agreement_email:
        queue_email(agreement.name)


def agreement_title(agreement):
    return " ".join(part.strip() for part in (agreement.name, agreement.last_name, agreement.first_name)
                    if part and part.strip())


def render_agreement(doc, contact, address):
    body = frappe.render_template((FILES / "agreement.html").read_text(encoding="utf-8"),
                                  {"doc": doc, "contact": contact, "address": address})
    return render_single_page(
        '<!doctype html><html lang="ru"><head><meta charset="utf-8"></head><body>'
        + body + "</body></html>"
    )


def render_single_page(html):
    options = {
        "margin-top": "9mm", "margin-bottom": "9mm",
        "margin-left": "10mm", "margin-right": "10mm",
    }
    content = get_pdf(html, options={**options, "page-size": "A4"})
    pdf = PdfReader(BytesIO(content))
    if len(pdf.pages) == 1:
        return content

    # A larger proportional sheet keeps the HTML flowing continuously before it is fitted to A4.
    factor = 1.0
    while len(pdf.pages) > 1 and factor < 5:
        factor = min(5, factor * (1 + 0.25 * (len(pdf.pages) - 1)))
        pdf = PdfReader(BytesIO(get_pdf(html, options={
            **options, "page-size": "Custom",
            "page-width": f"{210 * factor:.2f}mm",
            "page-height": f"{297 * factor:.2f}mm",
        })))

    width, height = PaperSize.A4
    writer = PdfWriter()
    if len(pdf.pages) == 1:
        page = pdf.pages[0]
        page.scale_to(width, height)
        writer.add_page(page)
    else:
        # Preserve every rendered page for inputs larger than the continuous sheet.
        heights = [float(page.mediabox.height) for page in pdf.pages]
        scale = min(height / sum(heights),
                    width / max(float(page.mediabox.width) for page in pdf.pages))
        page = writer.add_blank_page(width, height)
        top = height
        for source, source_height in zip(pdf.pages, heights):
            top -= source_height * scale
            left = (width - float(source.mediabox.width) * scale) / 2
            page.merge_transformed_page(source, Transformation().scale(scale).translate(left, top))
    output = BytesIO()
    writer.write(output)
    return output.getvalue()


def queue_email(name):
    agreement = frappe.get_doc(AGREEMENT, name, for_update=True)
    if not agreement.custom_agreement_email or agreement.custom_agreement_email_queue:
        return
    frappe.db.savepoint("rutv_agreement_email")
    try:
        template = frappe.get_doc("Email Template", EMAIL_TEMPLATE)
        if not template.enabled:
            return
        account = EmailAccount.find_outgoing(match_by_doctype=DEAL, _raise_error=True)
        deal = frappe.get_doc(DEAL, agreement.deal)
        rendered = template.get_formatted_email(deal.as_dict(), sender=account.email_id)
        communication = agreement_communication(agreement, account, **rendered)
        queue = frappe.sendmail(
            recipients=[agreement.custom_agreement_email],
            sender=account.email_id,
            subject=rendered["subject"], message=rendered["message"],
            reference_doctype=AGREEMENT, reference_name=agreement.name,
            communication=communication.name, attachments=[{"fid": agreement.custom_pdf_file}], delayed=True,
        )
        if not queue:
            frappe.throw(_("The agreement could not be added to the email queue."))
        frappe.db.set_value(AGREEMENT, name, {QUEUE_FIELD: queue.name, DELIVERY_FIELD: queue.status,
                                             "custom_delivery_error": None})
        communication.set_delivery_status()
    except Exception:
        frappe.db.rollback(save_point="rutv_agreement_email")
        frappe.log_error(title=f"Agreement email {name}")
        frappe.db.set_value(AGREEMENT, name, {
            DELIVERY_FIELD: QUEUE_FAILED,
            "custom_delivery_error": _("Unable to queue agreement email."),
        })


def agreement_communication(agreement, account, subject, message, queue=None):
    existing = agreement.get(COMMUNICATION_FIELD) or (queue.communication if queue else None)
    if existing and frappe.db.exists("Communication", existing):
        communication = frappe.get_doc("Communication", existing)
    else:
        communication = frappe.get_doc({
            "doctype": "Communication", "communication_type": "Communication",
            "communication_medium": "Email", "sent_or_received": "Sent",
            "reference_doctype": DEAL, "reference_name": agreement.deal,
            "subject": subject, "content": message, "email_template": EMAIL_TEMPLATE,
            "sender": (queue.sender if queue else None) or account.email_id,
            "recipients": agreement.custom_agreement_email, "email_account": account.name,
            "communication_date": queue.creation if queue else None, "has_attachment": 1,
            "delivery_status": agreement.get(DELIVERY_FIELD) if queue else None,
        })
        communication.flags.skip_add_signature = True
        communication.insert(ignore_permissions=True)
        if queue:
            frappe.db.set_value("Communication", communication.name, "creation", queue.creation,
                                update_modified=False)
        document = frappe.get_doc("File", agreement.custom_pdf_file)
        attachment = frappe.get_doc({
            "doctype": "File", "file_name": document.file_name, "file_url": document.file_url,
            "is_private": 1, "file_size": document.file_size, "content_hash": document.content_hash,
            "attached_to_doctype": "Communication", "attached_to_name": communication.name,
        })
        attachment.flags.copy_from_existing_file = True
        attachment.insert(ignore_permissions=True)
    frappe.db.set_value(AGREEMENT, agreement.name, COMMUNICATION_FIELD, communication.name)
    if queue:
        queue.db_set("communication", communication.name)
        communication.set_delivery_status()
    return communication


def repair_existing_agreement(name):
    agreement = frappe.get_doc(AGREEMENT, name, for_update=True)
    file = frappe.get_doc("File", agreement.custom_pdf_file, for_update=True)
    filename = f"{agreement.name}.pdf"
    url = f"/private/files/{filename}"
    if file.file_url != url:
        source = Path(file.get_full_path())
        target = source.with_name(filename)
        if not target.exists():
            os.link(source, target)
            frappe.db.after_rollback.add(lambda: target.unlink(missing_ok=True))
        elif not os.path.samefile(source, target) and source.read_bytes() != target.read_bytes():
            frappe.throw(_("The corrected agreement filename is already in use."))
        for old_name in frappe.get_all("File", filters={"file_url": file.file_url}, pluck="name"):
            frappe.db.set_value("File", old_name, {"file_name": filename, "file_url": url})
    frappe.db.set_value(DEAL, agreement.deal, {
        "lead_name": agreement_title(agreement), "custom_rutv_agreement_pdf": url,
    }, update_modified=False)

    queue_name = agreement.custom_agreement_email_queue
    if not agreement.custom_agreement_email or not queue_name or not frappe.db.exists("Email Queue", queue_name):
        return
    queue = frappe.get_doc("Email Queue", queue_name, for_update=True)
    account = queue.get_email_account(raise_error=True)
    rendered = Parser(policy=policy.default).parsestr(queue.message)
    body = rendered.get_body(preferencelist=("html", "plain"))
    if body is None:
        frappe.throw(_("Unable to read the original agreement email."))
    agreement_communication(agreement, account, str(rendered.get("Subject") or agreement.name),
                            body.get_content(), queue=queue)


class AgreementEmailQueue:
    def update_status(self, status, commit=False, **kwargs):
        if self.reference_doctype == AGREEMENT and self.reference_name:
            agreement = frappe.db.get_value(
                AGREEMENT, {"name": self.reference_name, QUEUE_FIELD: self.name},
                "name", for_update=True,
            )
            if agreement:
                frappe.db.set_value(AGREEMENT, agreement, DELIVERY_FIELD, status, update_modified=False)
        return super().update_status(status, commit=commit, **kwargs)


def get_agreement(deal, permission, *, lock=False):
    doc = frappe.get_doc(DEAL, deal)
    doc.check_permission(permission)
    if not doc.custom_rutv_latest_agreement:
        frappe.throw(_("This deal has no agreement."))
    agreement = frappe.get_doc(AGREEMENT, doc.custom_rutv_latest_agreement, for_update=lock)
    if agreement.deal != doc.name:
        frappe.throw(_("Agreement does not belong to this deal."))
    return doc, agreement


@frappe.whitelist()
def delivery_status(deal):
    doc, agreement = get_agreement(deal, "read")
    if not agreement.custom_agreement_email:
        return {"status": _("The primary Contact had no email address when the agreement was issued."), "can_retry": False}
    queued_status = frappe.db.get_value("Email Queue", agreement.custom_agreement_email_queue, "status") \
        if agreement.custom_agreement_email_queue else None
    stored_status = agreement.get(DELIVERY_FIELD)
    status = queued_status or stored_status
    if not queued_status and status not in ("Sent", "Error", QUEUE_FAILED):
        status = _("Delivery status unavailable.") if agreement.custom_agreement_email_queue else _("Agreement email has not been queued.")
    can_retry = status in ("Error", QUEUE_FAILED) or not agreement.custom_agreement_email_queue
    return {
        "status": status,
        "can_retry": bool(can_retry and doc.has_permission("write")),
    }


@frappe.whitelist(methods=["POST"])
def retry_email(deal):
    _, agreement = get_agreement(deal, "write", lock=True)
    if not agreement.custom_agreement_email or agreement.get(DELIVERY_FIELD) == "Sent":
        return
    queue_name = agreement.custom_agreement_email_queue
    queued_status = frappe.db.get_value("Email Queue", queue_name, "status", for_update=True) if queue_name else None
    if queued_status:
        if queued_status == "Error":
            frappe.get_doc("Email Queue", queue_name).update_status("Not Sent", retry=0, error=None)
        return
    if queue_name:
        if agreement.get(DELIVERY_FIELD) != "Error":
            return
        frappe.db.set_value(AGREEMENT, agreement.name, QUEUE_FIELD, None)
    queue_email(agreement.name)


def apply():
    for field in ("custom_contract_comments",):
        if not frappe.get_meta(DEAL).has_field(field):
            create_custom_fields({DEAL: [{
                "fieldname": field, "label": "Agreement Comments", "fieldtype": "Small Text",
                "insert_after": NUMBER_FIELD, "no_copy": 1,
            }]})
    create_custom_fields({AGREEMENT: [
        {"fieldname": "custom_pdf_file", "label": "Agreement PDF", "fieldtype": "Link",
         "options": "File", "read_only": 1, "no_copy": 1},
        {"fieldname": "custom_agreement_email", "label": "Agreement Recipient", "fieldtype": "Data",
         "options": "Email", "read_only": 1, "no_copy": 1},
        {"fieldname": "custom_agreement_email_queue", "label": "Delivery Queue", "fieldtype": "Link",
         "options": "Email Queue", "read_only": 1, "no_copy": 1},
        {"fieldname": "custom_delivery_error", "label": "Delivery Error", "fieldtype": "Small Text",
         "read_only": 1, "no_copy": 1},
        {"fieldname": DELIVERY_FIELD, "label": "Agreement Delivery Status", "fieldtype": "Data",
         "read_only": 1, "no_copy": 1},
    ]}, update=True)
    frappe.db.set_value("DocType", AGREEMENT, "autoname", "RUTV-.#####")
    first_name = frappe.db.get_value("DocField", {"parent": AGREEMENT, "fieldname": "first_name"}, "name")
    frappe.db.set_value("DocField", first_name, "reqd", 0)
    frappe.db.sql("""INSERT INTO tabSeries (name, current) VALUES (%s, 59999)
                     ON DUPLICATE KEY UPDATE current = GREATEST(current, 59999)""", "RUTV-")
    apply_form_action()
    configure_agreement_email()
    frappe.clear_cache(doctype=AGREEMENT)
    frappe.db.sql("""
        UPDATE `tabRuTV Agreement` AS agreement
        INNER JOIN `tabEmail Queue` AS queue ON queue.name = agreement.custom_agreement_email_queue
        SET agreement.custom_agreement_delivery_status = queue.status
        WHERE COALESCE(agreement.custom_agreement_delivery_status, '') = ''
    """)


def configure_agreement_email():
    create_custom_fields({AGREEMENT: [{
        "fieldname": COMMUNICATION_FIELD, "label": "Deal Email Activity",
        "fieldtype": "Link", "options": "Communication", "read_only": 1, "no_copy": 1,
        "insert_after": QUEUE_FIELD,
    }]}, update=True)
    if not frappe.db.exists("Email Template", EMAIL_TEMPLATE):
        upsert("Email Template", EMAIL_TEMPLATE, {
            "subject": EMAIL_SUBJECT, "response": EMAIL_BODY, "reference_doctype": DEAL, "enabled": 1,
        })


def apply_form_action():
    upsert("CRM Form Script", SCRIPT, {
        "dt": DEAL, "view": "Form", "enabled": 1,
        "script": (FILES / "agreement.js").read_text(encoding="utf-8"),
    })
