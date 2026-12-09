<template>
  <Button
    v-if="phone"
    data-rutv-zadarma-header
    :label="expanded ? __('Minimize phone') : __('Phone')"
    :aria-expanded="expanded"
    iconLeft="lucide-phone"
    @click="phone.toggle()"
  />
</template>

<script setup>
import { useZadarmaPhone, useZadarmaPhoneExpanded } from '@/composables/useZadarmaPhone'

const phone = useZadarmaPhone()
const expanded = useZadarmaPhoneExpanded()
</script>

<style scoped>
:global(body:has([data-rutv-zadarma-header]) [data-rutv-zadarma-minimize]) {
  display: none;
}
</style>
