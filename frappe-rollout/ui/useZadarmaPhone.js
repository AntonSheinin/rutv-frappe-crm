import { shallowRef } from 'vue'

const phone = shallowRef(window.rutvZadarmaPhone)
const expanded = shallowRef(Boolean(phone.value?.expanded))

window.addEventListener('rutv-zadarma-availability', () => {
  phone.value = window.rutvZadarmaPhone
  expanded.value = Boolean(phone.value?.expanded)
})

export function useZadarmaPhone() {
  return phone
}

export function useZadarmaPhoneExpanded() {
  return expanded
}
