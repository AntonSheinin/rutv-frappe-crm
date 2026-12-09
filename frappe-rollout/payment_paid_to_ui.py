from pathlib import Path


def replace(path, original, replacement):
    source = path.read_text(encoding="utf-8")
    if source.count(original) != 1:
        raise RuntimeError(f"Unexpected payment layout markup in {path}")
    path.write_text(source.replace(original, replacement), encoding="utf-8")


src = Path("apps/crm/frontend/src/components")
replace(src / "FieldLayout/Field.vue", """    ['payment_type', 'Payment Type'],
  ],
  custom_paid_to: [['recipient', 'Recipient']],""", """    ['payment_type', 'Payment Type'],
    ['paid_to', 'Paid To'],
  ],""")
replace(src / "Activities/DataFields.vue", "DataFields-rutv-layout-v4", "DataFields-rutv-layout-v5")
