<template>
  <Select
    class="w-full"
    :model-value="selectedDuration"
    :options="options"
    :placeholder="__('Select duration')"
    @update:model-value="(value) => emit('change', value ? Number(value) : null)"
  />
</template>

<script setup>
import { Select } from 'frappe-ui'
import { computed } from 'vue'
import { formatDuration } from '@/utils'

const props = defineProps({ value: { type: [Number, String], default: null } })
const emit = defineEmits(['change'])
const durations = [15, 30, 45, 60, 75, 90, 105, 120, 150, 180, 210, 240].map((minutes) => minutes * 60)
const selectedDuration = computed(() => Number(props.value) || null)

const options = computed(() => {
  const seconds = [...durations]
  if (selectedDuration.value && !seconds.includes(selectedDuration.value)) {
    seconds.push(selectedDuration.value)
    seconds.sort((first, second) => first - second)
  }
  return [
    { label: __('No duration'), value: '' },
    ...seconds.map((value) => ({ label: formatDuration(value), value })),
  ]
})
</script>
