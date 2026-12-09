<template>
  <div aria-hidden="true" class="invisible pointer-events-none absolute top-0 left-0 h-0 w-0 overflow-hidden">
    <div ref="labels" class="w-max whitespace-nowrap text-base font-medium">
      <div class="px-2">{{ __('Status') }}</div>
      <div v-for="status in dealStatuses.data" :key="status.name" class="px-2">
        {{ status.name }}
      </div>
    </div>
  </div>
</template>

<script setup>
import { statusesStore } from '@/stores/statuses'
import { useElementSize } from '@vueuse/core'
import { ref, watch } from 'vue'

const columnWidth = defineModel({ type: String, required: true })
const { dealStatuses } = statusesStore()
const labels = ref(null)
const { width } = useElementSize(labels)

watch(width, (pixels) => {
  if (pixels && dealStatuses.data?.length) columnWidth.value = `${Math.ceil(pixels) + 2}px`
})
</script>
