import base64
import json
import os

import frappe
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from frappe.utils import add_months, getdate

from rutv_crm_pipeline import card_vault as vault, deals

os.chdir("sites")
frappe.init(site="rollout-r35.local")
frappe.connect()
frappe.set_user("Administrator")


def rejected(callback, exception):
    frappe.db.savepoint("expected_card_failure")
    try:
        callback()
    except exception:
        frappe.db.rollback(save_point="expected_card_failure")
    else:
        raise AssertionError("Expected rejection")


def user(email, roles):
    return frappe.get_doc({"doctype": "User", "email": email, "first_name": "Card Vault QA",
                           "send_welcome_email": 0, "roles": [{"role": role} for role in roles]}).insert().name


try:
    staff = user("vault-staff@example.invalid", ["Sales User", vault.ROLE])
    restricted = user("vault-restricted@example.invalid", ["Sales User", vault.ROLE])
    ordinary = user("vault-ordinary@example.invalid", ["Sales User"])
    product = frappe.get_doc({"doctype": "CRM Product", "product_code": "CARD-QA",
                             "product_name": "Test Installments"}).insert()
    contact = frappe.get_doc({"doctype": "Contact", "first_name": "Card",
                             "last_name": "QA", "custom_identity_document_number": "123456789",
                             "phone_nos": [{"phone": "+972500000010", "is_primary_mobile_no": 1}]}).insert()
    docname = deals.create({
        "contact": contact.name, "deal_owner": staff,
        "products": [{"product_code": product.name, "product_name": product.product_name, "qty": 1, "rate": 250}],
        "custom_credit_card_payment": 1, "custom_credit_card_installment_amount": 125,
        "custom_credit_card_installment_count": 2,
    })
    frappe.set_user(ordinary)
    assert vault.describe(docname) == {"allowed": False}
    rejected(lambda: vault.reveal_card(docname), frappe.PermissionError)
    frappe.set_user(restricted)
    rejected(lambda: vault.describe(docname), frappe.PermissionError)
    rejected(lambda: vault.reveal_card(docname), frappe.PermissionError)
    frappe.set_user(staff)
    assert vault.describe(docname)["can_store"]
    test_number = "4242424242424242"
    expiry = add_months(getdate(), 12).strftime("%Y-%m")
    public = serialization.load_der_public_key(base64.b64decode(vault.capture_key(docname)))

    def submit(values, label=docname):
        sealed = base64.b64encode(public.encrypt(
            json.dumps(values).encode(), padding.OAEP(
                mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=label.encode(),
            ),
        )).decode()
        vault.store_card(docname, sealed)

    rejected(lambda: submit({"number": test_number, "expiry": expiry, "cvv": "000"}), frappe.ValidationError)
    rejected(lambda: submit({"number": test_number, "expiry": expiry}, label="OTHER-DEAL"), frappe.ValidationError)
    submit({"number": test_number, "expiry": expiry})
    summary = vault.describe(docname)
    assert summary["can_reveal"] and summary["last_four"] == "4242"
    assert test_number not in json.dumps(summary)
    assert test_number.encode() not in vault.record(docname, for_reveal=True).ciphertext
    assert test_number not in frappe.as_json(frappe.get_doc("CRM Deal", docname).as_dict())
    assert vault.reveal_card(docname) == {"number": test_number, "seconds": 20}
    assert "no-store" in frappe.local.response_headers["Cache-Control"]
    deal = frappe.get_doc("CRM Deal", docname)
    deal.append("custom_payments", {"amount": 125})
    deal.save()
    assert deal.custom_outstanding_balance == 125 and vault.describe(docname)["can_reveal"]
    assert vault.reveal_card(docname)["number"] == test_number
    deal.append("custom_payments", {"amount": 125})
    deal.save()
    assert deal.custom_outstanding_balance == 0 and not vault.record(docname)
    rejected(lambda: vault.reveal_card(docname), frappe.ValidationError)
    rejected(lambda: submit({"number": test_number, "expiry": expiry}), frappe.ValidationError)
    events = frappe.db.sql(f"SELECT action, account FROM `{vault.AUDIT}` WHERE deal=%s ORDER BY id", docname)
    assert list(events) == [("saved", staff), ("revealed", staff), ("revealed", staff), ("settled", staff)], events
    print("Verified restricted access, ciphertext storage, timed reveal, audit, and retention through installment settlement.")
finally:
    frappe.db.rollback()
    frappe.destroy()
