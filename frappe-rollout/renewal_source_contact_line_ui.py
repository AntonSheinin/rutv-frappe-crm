from pathlib import Path


def replace(path, original, replacement):
    source = path.read_text(encoding="utf-8")
    if source.count(original) != 1:
        raise RuntimeError(f"Unexpected renewal or contact markup in {path}")
    path.write_text(source.replace(original, replacement), encoding="utf-8")


src = Path("apps/crm/frontend/src/components")
field = src / "FieldLayout/Field.vue"
replace(field, "import Grid from '@/components/Controls/Grid.vue'", """import Grid from '@/components/Controls/Grid.vue'
import RenewalSourceName from '@/components/RenewalSourceName.vue'""")
replace(field, '''    <FormControl
      v-else-if="
        (field.read_only || field.fieldtype === 'Read Only') &&''', '''    <RenewalSourceName
      v-else-if="field.fieldname === 'custom_rutv_renewal_source' && data[field.fieldname]"
      :key="data[field.fieldname]"
      :deal-id="data[field.fieldname]"
    />
    <FormControl
      v-else-if="
        (field.read_only || field.fieldtype === 'Read Only') &&''')

contact = src / "DealContactDetails.vue"
replace(contact, '''      v-if="contact.street_address || contact.address_city"
      class="flex items-start gap-1 pl-1"
    >
      <MapPinIcon class="mt-1.5 h-4 w-4 shrink-0" aria-hidden="true" />
      <div class="min-w-0 flex-1 break-words px-2.5 py-1.5">
        <div v-if="contact.street_address" dir="auto">{{ contact.street_address }}</div>
        <div v-if="contact.address_city" dir="auto">{{ contact.address_city }}</div>
      </div>''', '''      v-if="contactAddress"
      class="flex min-w-0 items-center gap-1 pl-1"
    >
      <MapPinIcon class="h-4 w-4 shrink-0" aria-hidden="true" />
      <div class="min-w-0 flex-1 truncate px-2.5 py-1.5" :title="contactAddress" dir="auto">
        {{ contactAddress }}
      </div>''')
replace(contact, "!visibleFields.length && !contact.phone && !contact.street_address && !contact.address_city",
        "!visibleFields.length && !contact.phone && !contactAddress")
replace(contact, "const contactDoc = reactive(", """const contactAddress = computed(() =>
  [...new Set([props.contact.street_address, props.contact.address_city].filter(Boolean))].join(', '),
)

const contactDoc = reactive(""")
