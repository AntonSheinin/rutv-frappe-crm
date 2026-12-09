import os
import sys
from io import BytesIO
from pathlib import Path

import frappe
from pypdf import PdfReader

from rutv_crm_pipeline.agreements import render_agreement
from rutv_crm_pipeline.customer_fields import calculate_deal_fields

root = Path(sys.argv[1])
root.mkdir(parents=True, exist_ok=True)
os.chdir("sites")
frappe.init(site="rollout-r32.local")
frappe.connect()
frappe.set_user("Administrator")

try:
    address = {
        "address_line1": "רחוב הנביאים 12 (Street A)",
        "address_line2": "דירה 4 (Apartment B)",
        "city": "Haifa",
        "country": "Israel",
        "state": "Region C",
        "pincode": "9876543",
    }
    contact = {"first_name": "Demo", "last_name": "Customer", "custom_identity_document_number": "123456789"}
    for count in (1, 20, 60, 120, 320):
        deal = frappe.new_doc("CRM Deal")
        deal.update(dict(
            currency="ILS", custom_contract_number="RUTV-60003",
            custom_subscription_start_date="2026-11-30", custom_rutv_inclusive_end="2027-11-29",
            custom_cash_payment=1, custom_cash_installment_amount=125 * count,
            custom_cash_installment_count=1,
        ))
        if count != 1:
            deal.custom_contract_comments = "\n".join(f"Комментарий {i:02d}" for i in range(1, 9))
        for index in range(1, count + 1):
            deal.append("products", {
                "product_name": f"Service-{index:04d} Extended product description " + "additional details " * (index % 5),
                "qty": 1, "rate": 125,
            })
        calculate_deal_fields(deal)
        pdf = render_agreement(deal, contact, address)
        reader = PdfReader(BytesIO(pdf))
        assert len(reader.pages) == 1, (count, len(reader.pages))
        page = reader.pages[0]
        assert abs(float(page.mediabox.width) - 595) < 1 and abs(float(page.mediabox.height) - 842) < 1
        text = " ".join(page.extract_text().split())
        for index in range(1, count + 1):
            assert f"Service-{index:04d}" in text, (count, index)
        assert text.index("Street A") < text.index("Apartment B") < text.index("Haifa")
        assert "ул." not in text and "Israel" not in text and "Region C" not in text and "9876543" not in text
        assert "преимущественную" in text and "RUTV-60003" in text
        if count != 1:
            assert "Комментарий 08" in text
        (root / f"agreement-{count}.pdf").write_bytes(pdf)
        print(f"{count} products: one A4 page with all rows, address fields, and agreement terms", flush=True)
finally:
    frappe.db.rollback()
    frappe.destroy()
