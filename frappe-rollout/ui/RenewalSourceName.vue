<template>
  <RouterLink
    v-if="source.data?.lead_name"
    :to="{ name: 'Deal', params: { dealId } }"
    :title="source.data.lead_name"
    class="block truncate rounded bg-surface-gray-2 px-2.5 py-1.5 text-sm text-ink-gray-8 hover:underline"
    dir="auto"
  >
    {{ source.data.lead_name }}
  </RouterLink>
  <div v-else class="px-2.5 py-1.5 text-sm text-ink-gray-5">
    {{ source.loading ? __('Loading…') : __('Deal name unavailable') }}
  </div>
</template>

<script setup>
import { createResource } from 'frappe-ui'

const props = defineProps({ dealId: { type: String, required: true } })

const source = createResource({
  url: 'frappe.client.get_value',
  method: 'GET',
  cache: ['renewal-source-deal-name', props.dealId],
  params: { doctype: 'CRM Deal', filters: props.dealId, fieldname: 'lead_name' },
  auto: true,
})
</script>
