from pathlib import Path


field = Path("apps/crm/frontend/src/components/FieldLayout/Field.vue")
source = field.read_text(encoding="utf-8")
columns = "  custom_payments: [['amount', 'Amount'], ['payment_date', 'Payment Date']],"
if source.count(columns) != 1:
    raise RuntimeError("The read-only payment columns have changed")
field.write_text(source.replace(columns, """  custom_payments: [
    ['amount', 'Amount'],
    ['payment_date', 'Payment Date'],
    ['payment_type', 'Payment Type'],
  ],"""), encoding="utf-8")
