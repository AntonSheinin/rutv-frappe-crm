from pathlib import Path


field = Path("apps/crm/frontend/src/components/FieldLayout/Field.vue")
source = field.read_text(encoding="utf-8")
replacements = {
    ''': data[field.fieldname]"
      type="text"
      :placeholder="getPlaceholder(field)"
      :disabled="true"''': ''': field.rutv_named_owner ? leadOwnerName : data[field.fieldname]"
      type="text"
      :placeholder="getPlaceholder(field)"
      :disabled="true"''',
    '      :value="data[field.fieldname] && getUser(data[field.fieldname]).full_name"': '''      :value="field.rutv_named_owner ? data[field.fieldname] : data[field.fieldname] && getUser(data[field.fieldname]).full_name"
      :selected-label="field.rutv_named_owner ? leadOwnerName : undefined"''',
    'const { users, getUser } = usersStore()': '''const { users, getUser } = usersStore()
const leadOwnerName = computed(() => data.value.lead_owner ? getUser(data.value.lead_owner).full_name : '')''',
}
for old, new in replacements.items():
    if source.count(old) != 1:
        raise RuntimeError("The lead owner field markup has changed")
    source = source.replace(old, new)
field.write_text(source, encoding="utf-8")
