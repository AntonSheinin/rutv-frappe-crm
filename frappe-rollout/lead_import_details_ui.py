from pathlib import Path


def replace(path, old, new):
    source = path.read_text(encoding="utf-8")
    if source.count(old) != 1:
        raise RuntimeError(f"Expected one match in {path}: {old}")
    path.write_text(source.replace(old, new), encoding="utf-8")


src = Path("apps/crm/frontend/src")
convert = src / "components/Modals/ConvertToDealModal.vue"
replace(convert, '<DealModal v-model="show"', '<DealModal v-if="contactReady" v-model="show"')
replace(convert, "import DealModal from '@/components/Modals/DealModal.vue'", """import DealModal from '@/components/Modals/DealModal.vue'
import { createResource } from 'frappe-ui'
import { reactive, ref } from 'vue'""")
replace(convert, """const defaults = {
  deal_owner: props.lead.lead_owner,
  contact: props.lead.custom_bitrix_primary_contact || props.lead.custom_rutv_matched_contact,
}""", """const contactReady = ref(!props.lead.custom_bitrix_imported)
const defaults = reactive({
  deal_owner: props.lead.lead_owner,
  contact: props.lead.custom_rutv_matched_contact,
})

if (!contactReady.value) {
  createResource({
    url: 'rutv_crm_pipeline.deals.lead_conversion_contact',
    params: { lead: props.lead.name },
    auto: true,
    onSuccess(contact) {
      if (contact) defaults.contact = contact
      contactReady.value = true
    },
    onError() {
      contactReady.value = true
    },
  })
}""")
replace(src / "components/Activities/DataFields.vue", "'DataFields-rutv-layout-v3'", "'DataFields-rutv-layout-v4'")
