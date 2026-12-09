from pathlib import Path


def patch_contact_creation_ui():
    path = Path("apps/crm/frontend/src/components/Modals/ContactModal.vue")
    source = path.read_text(encoding="utf-8")
    changes = {
        """:size="'xl'" bare>""": """:size="'3xl'" bare>""",
        "cache: ['QuickEntry-rutv-layout-v1', 'Contact']":
            "cache: ['QuickEntry-rutv-layout-v3', 'Contact']",
        """            if (field.fieldname == 'email_id') {
              field.read_only = false
            } else if (field.fieldname == 'mobile_no') {
              field.read_only = false
            } else if (field.fieldname == 'address') {
              field.create = (value, close) => {
                _contact.doc.address = value""":
            """            if (['email_id', 'mobile_no', 'phone'].includes(field.fieldname)) {
              field.read_only = false
            } else if (field.fieldname == 'address') {
              field.create = (_value, close) => {""",
        """  if (_contact.doc.email_id) {
    _contact.doc.email_ids = [
      { email_id: _contact.doc.email_id, is_primary: 1 },
    ]
    delete _contact.doc.email_id
  }

  if (_contact.doc.mobile_no) {
    _contact.doc.phone_nos = [
      { phone: _contact.doc.mobile_no, is_primary_mobile_no: 1 },
    ]
    delete _contact.doc.mobile_no
  }

  await triggerOnBeforeCreate?.()

  insertContact.submit({
    doc: {
      doctype: 'Contact',
      ..._contact.doc,
    },
  })
}""":
            """  await triggerOnBeforeCreate?.()

  const { email_id, mobile_no, phone, ...doc } = _contact.doc
  if (email_id) doc.email_ids = [{ email_id, is_primary: 1 }]
  if (phone || mobile_no) {
    doc.phone_nos = withPrimaryContactNumbers(doc.phone_nos, phone, mobile_no)
  }

  insertContact.submit({ doc: { doctype: 'Contact', ...doc } })
}

function withPrimaryContactNumbers(existingRows, phone, mobileNo) {
  const rows = (existingRows || []).map((row) => ({ ...row }))
  for (const [number, flag] of [
    [phone, 'is_primary_phone'],
    [mobileNo, 'is_primary_mobile_no'],
  ]) {
    if (!number) continue
    for (const row of rows) row[flag] = 0
    let row = rows.find((entry) => entry.phone === number)
    if (!row) {
      row = { phone: number }
      rows.push(row)
    }
    row[flag] = 1
  }
  return rows
}""",
    }
    for original, replacement in changes.items():
        if source.count(original) != 1:
            raise ValueError(f"Expected one occurrence of {original}")
        source = source.replace(original, replacement, 1)
    path.write_text(source, encoding="utf-8")


if __name__ == "__main__":
    patch_contact_creation_ui()
