import json
import os
from uuid import uuid4

import frappe
from rutv_crm_pipeline import deals


def run(search):
    os.chdir("sites")
    frappe.init(site="crm.rutv.co.il")
    frappe.connect()
    frappe.set_user("Administrator")
    frappe.flags.in_test = True
    created = []

    def insert(doctype, **fields):
        result = frappe.get_doc({"doctype": doctype, **fields}).insert()
        created.append((doctype, result.name))
        return result

    def test_sales_user(marker):
        email = f"{marker.lower()}@example.invalid"
        # Run the permission check with a real Sales User role and no account setup hooks.
        user = frappe.get_doc({"doctype": "User", "name": email, "email": email,
                               "first_name": marker, "enabled": 1, "user_type": "System User"})
        user.db_insert()
        created.append((user.doctype, user.name))
        role = user.append("roles", {"role": "Sales User"})
        role.db_insert()
        created.append((role.doctype, role.name))
        return user.name

    def expect(query, *docs):
        results = search(query)["matches"]
        wanted = {(doc.doctype, doc.name) for doc in docs}
        found = {(row["doctype"], row["name"]) for row in results}
        assert wanted <= found, (query, wanted - found)
        assert len(results) == len(found)
        assert all(set(row) == {"doctype", "name", "title", "route"} for row in results)
        return results

    try:
        marker = f"Qa{uuid4().hex[:8]}"
        address = insert("Address", address_title=marker, address_type="Billing",
                         address_line1=f"23 {marker} Street", city="Haifa", country="Israel", pincode="12345")
        lead = insert("CRM Lead", first_name=f"{marker}Lead", last_name="Example", custom_address=address.name)
        contact = insert("Contact", first_name=f"{marker}Contact", last_name="Example", address=address.name,
                         custom_identity_document_number="023214567",
                         phone_nos=[{"phone": "+1 202 555 0142", "is_primary_mobile_no": 1},
                                    {"phone": "054-010-9123"}],
                         email_ids=[{"email_id": f"{marker}@example.invalid", "is_primary": 1},
                                    {"email_id": f"{marker}.alternate@example.invalid"}])
        product = insert("CRM Product", product_code=f"{marker}-package", product_name=f"{marker} Package")
        deal = frappe.get_doc("CRM Deal", deals.create({
            "contact": contact.name,
            "lead_name": f"{marker} Service Renewal",
            "products": [{"product_code": product.name, "product_name": product.product_name, "qty": 1, "rate": 10}],
            "custom_cash_payment": 10,
            "custom_cash_installment_amount": 10,
            "custom_cash_installment_count": 1,
        }))
        created.append((deal.doctype, deal.name))
        insert("Address", address_title=f"{marker}Office", address_type="Office",
               address_line1=f"{marker} Annex", city="Haifa", country="Israel",
               links=[{"link_doctype": "CRM Deal", "link_name": deal.name}])

        expect(f"Example {marker}Lead", lead)
        results = expect(f"{marker}Contact Example", contact, deal)
        assert next(row["title"] for row in results if row["name"] == deal.name) == deal.lead_name
        expect(f"23 {marker} Haifa", lead, contact, deal)
        expect(f"{marker} Annex", deal)
        expect("+972 (54) 010 9123", contact, deal)
        expect(f"{marker}.alternate@example.invalid", contact, deal)
        expect("023214567", contact, deal)
        expect(f"{marker}-package", deal)
        expect(deal.name, deal)
        recent = json.dumps({"Contact": [contact.name], "CRM Deal": [deal.name]})
        assert {row["name"]: row["title"] for row in search(recent_names=recent)["recent"]} == {
            deal.name: deal.lead_name, contact.name: contact.full_name,
        }

        restricted = test_sales_user(marker)
        frappe.db.set_value("CRM Deal", deal.name, {"deal_owner": restricted, "lead": lead.name})
        frappe.db.set_value("CRM Lead", lead.name, "lead_owner", "Administrator")
        frappe.set_user(restricted)
        expect(f"23 {marker} Haifa", contact, deal)
        assert search(f"{marker}Lead")["matches"] == []
        print("Verified that a Sales User can find their deal and cannot match it through a hidden lead.")

        frappe.set_user("Guest")
        assert search(marker)["matches"] == []
        assert search(recent_names=recent)["recent"] == []
        print("Matched names, Deal ID and product, secondary phone/email, and linked street/city. Checked recents and denied access.")
    finally:
        frappe.set_user("Administrator")
        frappe.db.rollback()
        try:
            assert all(not frappe.db.exists(doctype, name) for doctype, name in created)
            print("Search test records rolled back.")
        finally:
            frappe.destroy()


if __name__ == "__main__":
    from rutv_crm_pipeline.record_search import search

    run(search)
