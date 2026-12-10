<template>
  <div v-if="summary?.allowed && (!storedOnly || summary.last_four)" class="mt-2 flex flex-wrap items-center gap-2 px-2 pb-2 text-sm">
    <span class="font-medium text-ink-gray-9">{{ __('Card Vault') }}</span>
    <span v-if="summary.last_four" class="text-ink-gray-8">
      {{ __('Card ending in {0}', [summary.last_four]) }} · {{ summary.expired
        ? __('Expired {0}', [summary.expiry]) : __('Expires {0}', [summary.expiry]) }}
    </span>
    <span v-else class="text-ink-gray-7">
      {{ Number(balance) > 0 ? __('No card saved.') : __('No outstanding credit card balance.') }}
    </span>
    <Button v-if="summary.can_store" size="sm" :label="__(summary.last_four ? 'Replace Card' : 'Save Card')" @click="editing = true" />
    <Button v-if="summary.can_reveal" size="sm" :label="__('Reveal Card Number')" :loading="busy" @click="reveal" />
    <Button v-if="summary.can_remove" size="sm" :label="__('Remove Card')" @click="confirmRemoval = true" />
    <ErrorMessage v-if="error" :message="error" class="w-full" />
  </div>

  <Dialog v-model:open="editing" :title="__('Save Card for Manual Installments')">
    <template #default>
      <div class="space-y-4">
        <label class="block">
          <span class="mb-1 block text-sm text-ink-gray-7">{{ __('Card Number') }}</span>
          <input ref="numberInput" type="password" autocomplete="off" inputmode="numeric" maxlength="26"
            class="w-full rounded border border-outline-gray-2 px-2 py-1.5 text-base text-ink-gray-9 bg-surface-gray-2" />
        </label>
        <label class="block">
          <span class="mb-1 block text-sm text-ink-gray-7">{{ __('Expiry Month and Year') }}</span>
          <input ref="expiryInput" type="month" autocomplete="off"
            class="w-full rounded border border-outline-gray-2 px-2 py-1.5 text-base text-ink-gray-9 bg-surface-gray-2" />
        </label>
        <ErrorMessage v-if="error" :message="error" />
      </div>
    </template>
    <template #actions>
      <Button variant="solid" :label="__('Save Card')" :loading="busy" @click="save" />
    </template>
  </Dialog>

  <Dialog v-model:open="visible" :title="__('Card Number for Terminal Entry')">
    <template #default>
      <p class="font-mono text-xl text-ink-gray-9 print:hidden" aria-live="off">{{ revealed }}</p>
      <p class="mt-2 text-sm text-ink-gray-6">{{ __('The number will hide automatically.') }}</p>
    </template>
    <template #actions>
      <Button :label="__('Hide Number')" @click="hide" />
    </template>
  </Dialog>

  <Dialog v-model:open="confirmRemoval" :title="__('Remove Saved Card')"
    :message="__('Remove the card stored for this deal?')">
    <template #actions>
      <Button theme="red" variant="solid" :label="__('Remove Card')" :loading="busy" @click="remove" />
    </template>
  </Dialog>
</template>

<script setup>
import { call, Dialog } from 'frappe-ui'
import { onMounted, onUnmounted, ref, watch } from 'vue'

const props = defineProps({
  storedOnly: { type: Boolean, default: false },
  deal: { type: String, required: true },
  balance: { type: [String, Number], default: null },
})
const summary = ref(null)
const editing = ref(false)
const visible = ref(false)
const confirmRemoval = ref(false)
const numberInput = ref(null)
const expiryInput = ref(null)
const revealed = ref('')
const error = ref('')
const busy = ref(false)
let timer
let active = true
let revealRequest = 0

function api(method, args = {}) {
  return call('rutv_crm_pipeline.card_vault.' + method, { deal: props.deal, ...args })
}

async function refresh() {
  try {
    const result = await api('describe')
    if (active) summary.value = result
  } catch {
    if (active && summary.value?.allowed) error.value = __('Unable to load the saved card.')
  }
}

function clearInputs() {
  if (numberInput.value) numberInput.value.value = ''
  if (expiryInput.value) expiryInput.value.value = ''
}

function hide() {
  revealRequest++
  clearTimeout(timer)
  revealed.value = ''
  visible.value = false
}

async function save() {
  if (busy.value) return
  error.value = ''
  const number = (numberInput.value?.value || '').replace(/[\s-]/g, '')
  const expiry = expiryInput.value?.value || ''
  if (!/^\d{12,19}$/.test(number) || !expiry) {
    error.value = __('Enter the card number and expiry month.')
    return
  }
  busy.value = true
  try {
    const key = await api('capture_key')
    if (!active || !editing.value) return
    const publicKey = await crypto.subtle.importKey(
      'spki', Uint8Array.from(atob(key), (c) => c.charCodeAt(0)),
      { name: 'RSA-OAEP', hash: 'SHA-256' }, false, ['encrypt'],
    )
    const encoder = new TextEncoder()
    const payload = encoder.encode(JSON.stringify({ number, expiry }))
    const encrypted = await crypto.subtle.encrypt(
      { name: 'RSA-OAEP', label: encoder.encode(props.deal) }, publicKey, payload,
    )
    payload.fill(0)
    if (!active || !editing.value) return
    clearInputs()
    await api('store_card', { sealed: btoa(String.fromCharCode(...new Uint8Array(encrypted))) })
    editing.value = false
    await refresh()
  } catch {
    clearInputs()
    error.value = __('Unable to save the card. Verify the card number and expiry month.')
  } finally {
    busy.value = false
  }
}

async function reveal() {
  if (busy.value) return
  error.value = ''
  busy.value = true
  const request = ++revealRequest
  try {
    const result = await api('reveal_card')
    if (!active || document.hidden || request !== revealRequest) return
    revealed.value = result.number.replace(/(\d{4})(?=\d)/g, '$1 ')
    visible.value = true
    timer = setTimeout(hide, result.seconds * 1000)
  } catch {
    error.value = __('Unable to reveal the card number.')
  } finally {
    busy.value = false
  }
}

async function remove() {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try {
    await api('remove_card')
    confirmRemoval.value = false
    await refresh()
  } catch {
    error.value = __('Unable to remove the saved card.')
  } finally {
    busy.value = false
  }
}

watch(editing, (open) => {
  error.value = ''
  if (!open) clearInputs()
})
watch(visible, (open) => { if (!open) hide() })
watch(() => props.balance, () => {
  hide()
  refresh()
})
onMounted(() => {
  refresh()
  window.addEventListener('blur', hide)
  document.addEventListener('visibilitychange', hide)
})
onUnmounted(() => {
  active = false
  hide()
  clearInputs()
  window.removeEventListener('blur', hide)
  document.removeEventListener('visibilitychange', hide)
})
</script>
