from pathlib import Path


def replace(path, old, new, count=1):
    source = path.read_text(encoding="utf-8")
    if source.count(old) != count:
        raise RuntimeError(f"Expected {count} matches in {path}: {old}")
    path.write_text(source.replace(old, new), encoding="utf-8")


src = Path("apps/crm/frontend/src")
controls = src / 'components/ViewControls.vue'
replace(controls, "import QuickFilterField from '@/components/QuickFilterField.vue'", """import QuickFilterField from '@/components/QuickFilterField.vue'
import { CONVERTED_STATUS, defaultFiltersFor, isConvertedFilter, selectLeadStatus } from '@/utils/leadStatusFilter'""")
replace(controls, 'const { getLeadStatus, getDealStatus } = statusesStore()', 'const { getLeadStatus, getDealStatus, leadStatuses } = statusesStore()')
replace(controls, '    default_filters: defaultFilters.value,', '    default_filters: defaultFiltersFor(props.doctype, filters, defaultFilters.value),', count=2)
replace(controls, '''      filters: params.filters,
      order_by: params.order_by,
      default_filters: defaultFiltersFor(props.doctype, filters, defaultFilters.value),''', '''      filters: params.filters,
      order_by: params.order_by,
      default_filters: defaultFiltersFor(props.doctype, params.filters, defaultFilters.value),''')
replace(controls, '''const currentFilters = computed(() =>
  resolveCurrentUser({
    ...(list.value.params?.filters || {}),
    ...defaultFilters.value,
  }),
)''', '''const currentFilters = computed(() => {
  const filters = list.value.params?.filters || {}
  return resolveCurrentUser({ ...filters, ...defaultFiltersFor(props.doctype, filters, defaultFilters.value) })
})''')
replace(controls, '''  return filters
})

const quickFilters = createResource({''', '''  return filters.map((filter) => {
    if (props.doctype !== 'CRM Lead' || filter.fieldname !== 'status') return filter
    return {
      ...filter,
      fieldtype: 'Select',
      options: [
        { label: '', value: '' },
        ...(leadStatuses.data || []).map(({ name }) => ({ label: __(name), value: name })),
        { label: __('Converted'), value: CONVERTED_STATUS },
      ],
      value: isConvertedFilter(params?.filters?.converted ?? defaultFilters.value.converted) ? CONVERTED_STATUS : filter.value,
    }
  })
})

const quickFilters = createResource({''')
replace(controls, '''function currentFilterValue(filter) {
  const value = list.value.params?.filters?.[filter.fieldname]''', '''function currentFilterValue(filter) {
  const filters = list.value.params?.filters
  if (props.doctype === 'CRM Lead' && filter.fieldname === 'status' && isConvertedFilter(filters?.converted ?? defaultFilters.value.converted)) {
    return CONVERTED_STATUS
  }
  const value = filters?.[filter.fieldname]''')
replace(controls, '''  let field = filter.fieldname
  if (value) {''', '''  let field = filter.fieldname
  if (props.doctype === 'CRM Lead' && field === 'status') {
    updateFilter(selectLeadStatus(filters, value))
    return
  }
  if (value) {''')
replace(controls, '''  listResource.params.filters = filters
  view.value.filters = filters''', '''  listResource.params.filters = filters
  listResource.params.default_filters = defaultFiltersFor(props.doctype, filters, defaultFilters.value)
  view.value.filters = filters''')

number = src / 'components/ZadarmaNumber.vue'
replace(number, 'v-if="phone && dialable"', 'v-if="target"')
replace(number, '''      <button
        type="button"
        class="min-w-0 truncate px-2 text-left text-base text-ink-gray-8 underline underline-offset-2 hover:text-ink-gray-9"
        :title="__('Call {0}', [number])"
        :aria-label="__('Call {0}', [number])"
        @click.stop="phone.dial(number)"
      >{{ number }}</button>''', '''      <a
        :href="`tel:${target}`"
        class="min-w-0 truncate px-2 text-left text-base text-ink-gray-8 underline underline-offset-2 hover:text-ink-gray-9"
        :title="__('Call {0}', [number])"
        :aria-label="__('Call {0}', [number])"
        @click.stop="dial"
      >{{ number }}</a>''')
replace(number, "import { useZadarmaPhone } from '@/composables/useZadarmaPhone'", """import { useZadarmaPhone } from '@/composables/useZadarmaPhone'
import { callEnabled } from '@/composables/telephony'
import { globalStore } from '@/stores/global'
import { callableNumber } from '@/utils/callableNumber'""")
replace(number, '''const dialable = computed(() => phone.value?.canDial(props.number))''', '''const target = computed(() => callableNumber(props.number))
const { makeCall } = globalStore()

function dial(event) {
  if (phone.value?.canDial(props.number)) {
    event.preventDefault()
    phone.value.dial(props.number)
  } else if (callEnabled.value) {
    event.preventDefault()
    makeCall(target.value)
  }
}''')

for table in ('LeadsListView', 'ContactsListView', 'DealsListView'):
    path = src / f'components/ListViews/{table}.vue'
    replace(path, '<script setup>', "<script setup>\nimport ZadarmaNumber from '@/components/ZadarmaNumber.vue'")
    replace(path, "column.key === 'mobile_no' && item", "['mobile_no', 'phone'].includes(column.key) && item")
    replace(path, '        <template #default="{ label }">\n', '''        <template #default="{ label }">
          <ZadarmaNumber v-if="['phone', 'mobile_no'].includes(column.key) && label" :number="label">
            <span class="truncate text-base">{{ getLabel(label, column) }}</span>
          </ZadarmaNumber>
''')
    selector = 'v-if="[\'modified\', \'creation\'].includes(column.key)"' if table == 'ContactsListView' else 'v-if="column.key === \'status\' && label"'
    replace(path, selector, selector.replace('v-if=', 'v-else-if='))

fields = src / 'components/FieldLayout/Field.vue'
replace(fields, '<script setup>', "<script setup>\nimport ZadarmaNumber from '@/components/ZadarmaNumber.vue'")
replace(fields, '''    <div v-if="field.fieldtype === 'Table' && field.read_only"''', '''    <ZadarmaNumber :number="phoneFieldNumber" :editable="!field.disabled">
    <div v-if="field.fieldtype === 'Table' && field.read_only"''')
replace(fields, '''    </div>
  </div>
</template>''', '''    </div>
    </ZadarmaNumber>
  </div>
</template>''')
replace(fields, '''              {{ key === 'payment_date' ?''', '''              <ZadarmaNumber v-if="key === 'phone'" :number="row[key]">{{ row[key] }}</ZadarmaNumber>
              <template v-else>{{ key === 'payment_date' ?''')
replace(fields, '''                : ['starts_at', 'ends_at'].includes(key) ? formatDate(row[key]) : row[key] }}''', '''                : ['starts_at', 'ends_at'].includes(key) ? formatDate(row[key]) : row[key] }}</template>''')
replace(fields, '''const preview = inject('preview')''', '''const preview = inject('preview')
const phoneFieldNumber = computed(() => {
  if (preview || !data.value.name || data.value.__newDocument || data.value.__islocal) return null
  const { fieldname, fieldtype, options } = props.field
  return fieldtype === 'Phone' || options === 'Phone' || ['phone', 'mobile_no'].includes(fieldname)
    ? data.value[fieldname] : null
})''')

grid = src / 'components/Controls/Grid.vue'
replace(grid, '<script setup>', "<script setup>\nimport ZadarmaNumber from '@/components/ZadarmaNumber.vue'")
replace(grid, '''                      :key="field.fieldname + '-inner'"
                    >
                      <FormControl''', '''                      :key="field.fieldname + '-inner'"
                    >
                      <ZadarmaNumber
                        :number="!row.__islocal && (field.fieldtype === 'Phone' || field.options === 'Phone' || ['phone', 'mobile_no'].includes(field.fieldname)) ? row[field.fieldname] : null"
                        :editable="!field.read_only"
                      >
                      <FormControl''')
replace(grid, '''                        @change="fieldChange($event.target.value, field, row)"
                      />
                    </template>
                  </div>
                </template>''', '''                        @change="fieldChange($event.target.value, field, row)"
                      />
                      </ZadarmaNumber>
                    </template>
                  </div>
                </template>''')

details = src / 'components/DealContactDetails.vue'
replace(details, '''    <div
      v-if="contact.street_address || contact.address_city"''', '''    <div v-if="contact.phone" class="flex items-center gap-1 pl-1">
      <PhoneIcon class="h-4 w-4 shrink-0" aria-hidden="true" />
      <ZadarmaNumber :number="contact.phone">{{ contact.phone }}</ZadarmaNumber>
    </div>
    <div
      v-if="contact.street_address || contact.address_city"''')
replace(details, 'v-if="!visibleFields.length && !contact.street_address && !contact.address_city"',
        'v-if="!visibleFields.length && !contact.phone && !contact.street_address && !contact.address_city"')

side = src / 'components/SidePanelLayout.vue'
replace(side, "  if (props.preview || !['CRM Lead', 'CRM Deal', 'Contact'].includes(props.doctype)) return null", "  if (props.preview) return null")

for page in ('Leads', 'Deals'):
    path = src / f'pages/{page}.vue'
    replace(path, "import ZadarmaPhoneButton from '@/components/ZadarmaPhoneButton.vue'",
            "import ZadarmaPhoneButton from '@/components/ZadarmaPhoneButton.vue'\nimport ZadarmaNumber from '@/components/ZadarmaNumber.vue'")
    replace(path, '''        <div
          v-else-if="getRow(itemName, titleField).label"''', '''        <ZadarmaNumber v-else-if="['phone', 'mobile_no'].includes(titleField) && getRow(itemName, titleField).label"
          :number="getRow(itemName, titleField).label">{{ getRow(itemName, titleField).label }}</ZadarmaNumber>
        <div
          v-else-if="getRow(itemName, titleField).label"''')
    replace(path, '''        <div v-else class="truncate text-base">
          {{ getRow(itemName, fieldName).label }}''', '''        <ZadarmaNumber v-else-if="['phone', 'mobile_no'].includes(fieldName) && getRow(itemName, fieldName).label"
          :number="getRow(itemName, fieldName).label">{{ getRow(itemName, fieldName).label }}</ZadarmaNumber>
        <div v-else class="truncate text-base">
          {{ getRow(itemName, fieldName).label }}''')
