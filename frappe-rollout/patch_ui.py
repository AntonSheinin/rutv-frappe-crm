import re
from pathlib import Path

src = Path("apps/crm/frontend/src")


def replace(path, old, new):
    file = src / path
    content = file.read_text()
    if old not in content:
        raise ValueError(f"{path}: {old!r} was not found")
    file.write_text(content.replace(old, new, 1))


def put(path, content):
    (src / path).write_text(content)


put("components/Modals/ConvertToDealModal.vue", """<template>
  <DealModal v-model="show" :defaults="defaults" :lead="lead.name" />
</template>

<script setup>
import DealModal from '@/components/Modals/DealModal.vue'

const props = defineProps({ lead: { type: Object, required: true } })
const show = defineModel({ type: Boolean })
const defaults = {
  deal_owner: props.lead.lead_owner,
  contact: props.lead.custom_rutv_matched_contact,
}
</script>
""")
path = "components/Modals/DealModal.vue"
replace(path, "  defaults: {", "  lead: { type: String, default: '' },\n  defaults: {")
replace(path, "params: { doc: deal.doc },", "params: { doc: deal.doc, lead: props.lead || undefined },")
replace(path, "  deal.doc.status = 'New'\n", """  deal.doc.status = 'New'
  deal.doc.custom_sales_pipeline ||= 'Phone Sales'
  deal.doc.custom_deal_type ||= 'New Sale'
  const counts = [
    'custom_credit_card_installment_count',
    'custom_recurring_card_payment_count',
    'custom_paypal_payment_count',
    'custom_cash_installment_count',
  ]
  for (const field of counts) deal.doc[field] ??= 1
  deal.doc.products = (deal.doc.products || []).map((row, index) => ({
    ...row, name: 'prefilled-' + index, __islocal: 1, idx: index + 1,
    doctype: 'CRM Products', parenttype: 'CRM Deal', parentfield: 'products',
  }))
""")
replace(path, "const dealStatuses = computed", """const methods = [
  ['credit_card_payment', 'credit_card_installment_amount', 'credit_card_installment_count', 'total_credit_card_payments'],
  ['recurring_card_payment', 'recurring_card_payment_amount', 'recurring_card_payment_count', 'total_recurring_card_payments'],
  ['paypal_payment', 'paypal_payment_amount', 'paypal_payment_count', 'total_paypal_payments'],
  ['cash_payment', 'cash_installment_amount', 'cash_installment_count', 'total_cash_payments'],
]
watch(() => methods.map(([enabled, amount, count]) => [
  deal.doc['custom_' + enabled],
  deal.doc['custom_' + amount],
  deal.doc['custom_' + count],
]), (values) => {
  values.forEach(([enabled, amount, count], index) => {
    deal.doc['custom_' + methods[index][3]] = enabled
      ? Math.round((Number(amount) || 0) * (Number(count) || 0) * 100) / 100 : 0
  })
}, { immediate: true })

const dealStatuses = computed""")

path = "pages/Deals.vue"
replace(path, "import { useRoute } from 'vue-router'", "import { useRoute, useRouter } from 'vue-router'")
replace(path, "import { Tooltip, Avatar, Dropdown }", "import { Tooltip, Avatar, Dropdown, call, toast }")
replace(path, "import { ref, reactive, computed, h }", "import { ref, reactive, computed, h, watch }")
replace(path, "const defaults = reactive({})", """const defaults = reactive({})
const router = useRouter()

watch(() => route.query.renew, async (name) => {
  if (typeof name !== 'string' || !name) return
  try {
    Object.assign(defaults, await call('rutv_crm_pipeline.deals.renewal_defaults', { deal: name }))
    showDealModal.value = true
  } catch (error) {
    toast.error(error.messages?.[0] || error.message)
  } finally {
    const { renew, ...query } = route.query
    router.replace({ query })
  }
}, { immediate: true })

watch(showDealModal, (open) => {
  if (!open) Object.keys(defaults).forEach((key) => delete defaults[key])
})""")

path = "components/FieldLayout/Field.vue"
replace(path, """    <FormControl
      v-if=""", """    <div v-if="field.fieldtype === 'Table' && field.read_only" class="overflow-x-auto">
      <table class="w-full text-sm text-ink-gray-8">
        <thead class="bg-surface-gray-2">
          <tr>
            <th v-for="([key, label]) in productColumns" :key="key" class="p-2 text-left">
              {{ __(label) }}
            </th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in data[field.fieldname]" :key="row.name" class="border-b border-outline-gray-2">
            <td v-for="([key]) in productColumns" :key="key" class="p-2">
              {{ row[key] }}
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <FormControl
      v-else-if=""")
path_obj = src / path
content = path_obj.read_text()
content = content.replace("<script setup>", """<script setup>
const productColumns = [
  ['product_code', 'Product'],
  ['product_name', 'Product Name'],
  ['qty', 'Quantity'],
  ['rate', 'Rate'],
  ['discount_percentage', 'Discount (%)'],
  ['net_amount', 'Net Amount'],
]""", 1)
path_obj.write_text(content)

path = "pages/Contact.vue"
replace(path, '<DealsListView\n          v-if=', """<DataFields v-if="tab.value === 'data'" doctype="Contact" :docname="contact.doc.name" class="px-5" />
        <DealsListView
          v-if=""")
replace(path, 'v-if="!rows.length"', 'v-if="tab.value === \'deals\' && !rows.length"')
replace(path, "import ErrorPage", "import DataFields from '@/components/Activities/DataFields.vue'\nimport ErrorPage")
replace(path, "const tabs = [", "const tabs = [\n  { value: 'data', label: 'Data', iconLeft: Icon },")
replace(path, "const activeTab = ref('deals')", "const activeTab = ref('data')")

path = "pages/MobileContact.vue"
replace(path, '<div v-if="tab.name == \'Details\'">', """<DataFields v-if="tab.value === 'data'" doctype="Contact" :docname="contact.doc.name" class="px-4" />
        <div v-else-if="tab.name == 'Details'">""")
replace(path, "import Icon from", "import DataFields from '@/components/Activities/DataFields.vue'\nimport Icon from")
replace(path, "const tabs = [", "const tabs = [\n  { value: 'data', label: __('Data'), iconLeft: DetailsIcon },")
replace(path, "const activeTab = ref('details')", "const activeTab = ref('data')")

path = "components/Modals/CreateDocumentModal.vue"
replace(path, "    if (typeof props.data === 'object') {", """    if (props.doctype === 'Address') doc.country = 'Israel'
    if (typeof props.data === 'object') {""")

# The RuTV forms use fixed field groups, so their layout editor cannot apply changes.
for modal in ("LeadModal", "ContactModal", "DealModal"):
    file = src / f"components/Modals/{modal}.vue"
    content = file.read_text()
    content, replaced = re.subn(r"^[ \t]*<Button\b(?:(?!/>)[\s\S])*?@click=\"openQuickEntryModal\"\s*/>\n",
                               "", content, count=1, flags=re.MULTILINE)
    if replaced != 1:
        raise ValueError(f"{file}: layout editor button was not found")
    content, removed = re.subn(r"\nfunction openQuickEntryModal\(\) \{.*?\n\}\n", "\n", content, count=1, flags=re.DOTALL)
    if removed != 1:
        raise ValueError(f"{file}: layout editor handler was not found")
    for line in (
        "import EditIcon from '@/components/Icons/EditIcon.vue'\n",
        "import { showQuickEntryModal, quickEntryProps } from '@/composables/modals'\n",
        "import { isMobileView } from '@/composables/settings'\n",
    ):
        content = content.replace(line, "")
    content = content.replace("const { isManager } = usersStore()\n", "")
    if "usersStore()" not in content:
        content = content.replace("import { usersStore } from '@/stores/users'\n", "")
    content = content.replace("getUser, isManager", "getUser")
    content = content.replace(", nextTick", "")
    file.write_text(content)

replace(
    "components/Activities/DataFields.vue",
    'v-if="isManager() && !isMobileView"',
    'v-if="isManager() && !isMobileView && ![\'CRM Lead\', \'CRM Deal\', \'Contact\'].includes(doctype)"',
)
