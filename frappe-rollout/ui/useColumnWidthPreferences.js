import { sessionStore } from '@/stores/session'
import { computed, onScopeDispose, ref, toValue, watch } from 'vue'
import { useRoute } from 'vue-router'
import { readColumnWidths, validColumnWidths, writeColumnWidths } from '@/utils/columnWidthStorage'

export function useTableWidthScope(table) {
  const route = useRoute()
  return computed(() => {
    const name = toValue(table)
    return name && [name, route?.name || '', route?.params?.viewType || '', route?.query?.view || ''].join(':')
  })
}

export function useColumnWidthPreferences(scope) {
  const session = sessionStore()
  const key = computed(() => {
    const table = toValue(scope)
    return session.user && table ? JSON.stringify(['rutv-crm-column-widths', session.user, table]) : ''
  })
  const saved = ref(null)
  const widths = computed(() => saved.value || {})

  function storage() {
    try {
      return window.localStorage
    } catch {
      return null
    }
  }

  function load() {
    saved.value = key.value ? readColumnWidths(storage(), key.value) : null
  }
  function storageChanged(event) {
    if ((event.key ?? event.detail) === key.value) load()
  }

  watch(key, load, { immediate: true, flush: 'sync' })
  window.addEventListener('storage', storageChanged)
  window.addEventListener('rutv-column-widths', storageChanged)
  onScopeDispose(() => {
    window.removeEventListener('storage', storageChanged)
    window.removeEventListener('rutv-column-widths', storageChanged)
  })

  function replaceWidths(value) {
    saved.value = validColumnWidths(value)
    if (key.value && writeColumnWidths(storage(), key.value, saved.value)) {
      window.dispatchEvent(new CustomEvent('rutv-column-widths', { detail: key.value }))
    }
  }

  function setWidth(column, width) {
    replaceWidths({ ...widths.value, [column]: width })
  }

  return { saved, widths, replaceWidths, setWidth }
}
