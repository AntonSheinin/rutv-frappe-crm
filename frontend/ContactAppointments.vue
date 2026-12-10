<template>
  <div v-if="Array.isArray(contact.custom_customer_appointments)" class="px-3 pt-3">
    <Button
      class="w-full"
      variant="subtle"
      iconLeft="lucide-calendar-days"
      :label="__('Appointments')"
      @click="open"
    />
    <Dialog v-model:open="visible" :title="__('Appointments')" size="xl" showCloseButton>
      <template #default>
        <Grid
          v-model="rows"
          v-model:parent="draft"
          doctype="RuTV Customer Appointment"
          parentDoctype="Contact"
          parentFieldname="custom_customer_appointments"
        />
        <ErrorMessage v-if="error" class="mt-3" :message="error" />
      </template>
      <template #actions>
        <Button variant="solid" :label="__('Save')" :loading="saving" @click="save" />
      </template>
    </Dialog>
  </div>
</template>

<script setup>
import Grid from '@/components/Controls/Grid.vue'
import { Dialog, call } from 'frappe-ui'
import { provide, ref } from 'vue'

const props = defineProps({ contact: { type: Object, required: true } })
const emit = defineEmits(['saved'])
const visible = ref(false)
const draft = ref({})
const rows = ref([])
const saving = ref(false)
const error = ref('')

provide('triggerOnChange', (field, value, row) => {
  row[field] = value
})

function open() {
  draft.value = { name: props.contact.name, modified: props.contact.modified }
  rows.value = JSON.parse(JSON.stringify(props.contact.custom_customer_appointments))
  error.value = ''
  visible.value = true
}

async function save() {
  saving.value = true
  error.value = ''
  try {
    const result = await call('rutv_crm_pipeline.customer_fields.save_contact_appointments', {
      contact: draft.value.name,
      modified: draft.value.modified,
      rows: rows.value,
    })
    emit('saved', result)
    visible.value = false
  } catch (err) {
    error.value = err.messages?.[0] || err.message
  } finally {
    saving.value = false
  }
}
</script>
