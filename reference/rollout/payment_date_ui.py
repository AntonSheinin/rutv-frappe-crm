from pathlib import Path


def replace(path, old, new):
    source = path.read_text(encoding="utf-8")
    if source.count(old) != 1:
        raise RuntimeError(f"Expected one match in {path}: {old}")
    path.write_text(source.replace(old, new), encoding="utf-8")


src = Path("apps/crm/frontend/src")
field = src / "components/FieldLayout/Field.vue"
link = src / "components/Controls/Link.vue"
replace(link, ':selected-label="addressLabel"', ':selected-label="addressLabel || props.selectedLabel"')
replace(link, "  modelValue: { type: String, default: '' },", "  modelValue: { type: String, default: '' },\n  selectedLabel: String,")
replace(field, "  custom_payments: [['amount', 'Amount']],", "  custom_payments: [['amount', 'Amount'], ['payment_date', 'Payment Date']],")
replace(field, "{{ ['starts_at', 'ends_at'].includes(key) ? formatDate(row[key]) : row[key] }}", '''{{ key === 'payment_date' ? formatDate(row[key], '', true)
                : ['starts_at', 'ends_at'].includes(key) ? formatDate(row[key]) : row[key] }}''')
replace(field, '''    <FormControl
      v-else-if="
        (field.read_only || field.fieldtype === 'Read Only') &&''', '''    <Dropdown
      v-else-if="field.rutv_deal_status_badge"
      :options="field.disabled ? [] : dealStatusOptions"
      align="start"
    >
      <template #default="{ open }">
        <Button
          :label="dealStatusLabel"
          :class="[dealStatusColor, 'rutv-status-fill']"
          :disabled="field.disabled"
          :iconRight="field.disabled ? undefined : open ? 'lucide-chevron-up' : 'lucide-chevron-down'"
        >
          <template #prefix><IndicatorIcon /></template>
          <span class="text-ink-gray-9">{{ dealStatusLabel }}</span>
        </Button>
      </template>
    </Dropdown>
    <FormControl
      v-else-if="
        (field.read_only || field.fieldtype === 'Read Only') &&''')
replace(field, '''        : data[field.fieldname]"
      type="text"
      :placeholder="getPlaceholder(field)"
      :disabled="true"''', '''        : field.rutv_named_owner ? dealOwnerName : data[field.fieldname]"
      type="text"
      :placeholder="getPlaceholder(field)"
      :disabled="true"''')
replace(field, '      :value="data[field.fieldname] && getUser(data[field.fieldname]).full_name"', '''      :value="field.rutv_named_owner ? data[field.fieldname] : data[field.fieldname] && getUser(data[field.fieldname]).full_name"
      :selected-label="field.rutv_named_owner ? dealOwnerName : undefined"''')
replace(field, "import { usersStore } from '@/stores/users'", "import { usersStore } from '@/stores/users'\nimport { statusesStore } from '@/stores/statuses'")
replace(field, '  Select,\n  Tooltip,', '  Select,\n  Dropdown,\n  Tooltip,')
replace(field, '  interpolateTemplate,\n', '  interpolateTemplate,\n  isTranslatable,\n')
replace(field, "const { users, getUser } = usersStore()", '''const { users, getUser } = usersStore()
const { getDealStatus, statusOptions } = statusesStore()
const dealOwnerName = computed(() => data.value.deal_owner ? getUser(data.value.deal_owner).full_name : '')
const dealStatusColor = computed(() => data.value.status ? getDealStatus(data.value.status)?.color : undefined)
const dealStatusLabel = computed(() => {
  const status = data.value.status || ''
  return isTranslatable('CRM Deal Status') ? __(status) : status
})
const dealStatusOptions = computed(() => {
  const doc = formDocument.value
  const choices = doc?.statuses?.length ? doc.statuses : doc?._statuses || []
  return statusOptions('deal', choices, (value) => fieldChange(value, field.value))
})''')
