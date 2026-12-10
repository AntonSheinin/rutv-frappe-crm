<template>
  <Button
    class="w-full justify-start"
    variant="subtle"
    :label="currentAddress?.label || (value ? __('Address') : legacyText || emptyLabel || __('Add Address'))"
    :title="currentAddress?.label || (!value ? legacyText : undefined)"
    :icon-left="value ? 'lucide-map-pin' : 'lucide-plus'"
    :disabled="disabled || Boolean(value && !currentAddress?.can_write)"
    @click="editAddress"
  />
</template>

<script setup>
import { Button, createResource } from 'frappe-ui'
import { computed, watch } from 'vue'
import { useDoctypeModal } from '@/composables/doctypeModal'
import { useTelemetry } from '@framework/ui/telemetry'

const props = defineProps({
  value: { type: String, default: '' },
  disabled: Boolean,
  legacyText: String,
  emptyLabel: String,
})
const emit = defineEmits(['change'])
const { showModal } = useDoctypeModal()
const { capture } = useTelemetry()
const address = createResource({ url: 'rutv_crm_pipeline.address_links.get_address_links' })
const currentAddress = computed(() => {
  const selected = address.data?.selected
  return selected?.value === props.value ? selected : null
})

function reloadAddress() {
  if (props.value) address.fetch({ selected: props.value, filters: { name: props.value } })
}

watch(() => props.value, reloadAddress, { immediate: true })

function editAddress() {
  if (props.disabled || (props.value && !currentAddress.value?.can_write)) return
  showModal({
    doctype: 'Address',
    name: props.value || null,
    defaults: !props.value && props.legacyText ? { address_line1: props.legacyText } : {},
    callbacks: {
      afterInsert: (doc) => {
        capture('address_created')
        emit('change', doc.name)
      },
      afterUpdate: reloadAddress,
    },
  })
}
</script>
