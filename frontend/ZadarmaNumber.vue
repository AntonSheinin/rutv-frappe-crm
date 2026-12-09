<template>
  <div v-if="target" class="flex min-w-0 items-center gap-1">
    <template v-if="editing">
      <div class="min-w-0 flex-1"><slot /></div>
      <Button
        variant="ghost"
        icon="lucide-check"
        :label="__('Done')"
        @click="editing = false"
      />
    </template>
    <template v-else>
      <a
        :href="`tel:${target}`"
        class="min-w-0 truncate px-2 text-left text-base text-ink-gray-8 underline underline-offset-2 hover:text-ink-gray-9"
        :title="__('Call {0}', [number])"
        :aria-label="__('Call {0}', [number])"
        @click.stop="dial"
      >{{ number }}</a>
      <Button
        v-if="editable"
        variant="ghost"
        icon="lucide-pencil"
        :tooltip="__('Edit phone number')"
        :aria-label="__('Edit phone number')"
        @click="editing = true"
      />
    </template>
  </div>
  <slot v-else />
</template>

<script setup>
import { computed, ref } from 'vue'
import { useZadarmaPhone } from '@/composables/useZadarmaPhone'
import { callEnabled } from '@/composables/telephony'
import { globalStore } from '@/stores/global'
import { callableNumber } from '@/utils/callableNumber'

const props = defineProps({
  number: { type: [String, Number], default: null },
  editable: { type: Boolean, default: false },
  deal: { type: Object, default: null },
})
const phone = useZadarmaPhone()
const editing = ref(false)
const target = computed(() => callableNumber(props.number))
const { makeCall } = globalStore()

function dial(event) {
  if (phone.value?.canDial(props.number)) {
    event.preventDefault()
    phone.value.dial(props.number, props.deal)
  } else if (callEnabled.value) {
    event.preventDefault()
    makeCall(target.value)
  }
}
</script>
