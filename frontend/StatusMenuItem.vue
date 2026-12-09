<template>
  <div
    class="rutv-status-menu-label relative -mx-2 -my-1.5 flex min-h-8 items-center gap-2 rounded px-2 py-1 text-base text-ink-gray-9"
  >
    <span
      aria-hidden="true"
      class="rutv-status-menu-background pointer-events-none absolute inset-0 rounded"
      :class="color"
    />
    <IndicatorIcon class="relative shrink-0" :class="color" aria-hidden="true" />
    <span class="relative">{{ label }}</span>
  </div>
</template>

<script setup>
import IndicatorIcon from '@/components/Icons/IndicatorIcon.vue'

defineProps({
  label: String,
  color: String,
})
</script>

<style scoped>
.rutv-status-menu-background {
  background-color: color-mix(in srgb, currentColor 17%, transparent);
}

[data-slot='item'][data-highlighted] .rutv-status-menu-label {
  box-shadow: inset 0 0 0 1px currentColor;
}

[data-slot='item'][data-highlighted] .rutv-status-menu-background {
  background-color: color-mix(in srgb, currentColor 30%, transparent);
}
</style>
