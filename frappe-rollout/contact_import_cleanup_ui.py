from pathlib import Path


def replace(path, original, replacement):
    source = path.read_text(encoding="utf-8")
    if source.count(original) != 1:
        raise RuntimeError(f"Unexpected read-only address or contact markup in {path}")
    path.write_text(source.replace(original, replacement), encoding="utf-8")


src = Path("apps/crm/frontend/src/components")
replace(src / "FieldLayout/Field.vue", '''    <FormControl
      v-else-if="
        (field.read_only || field.fieldtype === 'Read Only') &&''', '''    <Link
      v-else-if="field.read_only && field.fieldtype === 'Link' && field.options === 'Address' && data[field.fieldname]"
      :value="data[field.fieldname]"
      doctype="Address"
      :disabled="true"
    />
    <FormControl
      v-else-if="
        (field.read_only || field.fieldtype === 'Read Only') &&''')

replace(src / "SidePanelLayout.vue", '''                        <div
                          v-if="
                            field.read_only &&''', '''                        <Link
                          v-if="field.read_only && field.fieldtype === 'Link' && field.options === 'Address' && doc[field.fieldname]"
                          :value="doc[field.fieldname]"
                          doctype="Address"
                          :disabled="true"
                        />
                        <div
                          v-else-if="
                            field.read_only &&''')

replace(src / "Activities/DataFields.vue", "DataFields-rutv-contact-v3", "DataFields-rutv-contact-v4")
