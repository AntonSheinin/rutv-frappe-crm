import { sessionStore } from '@/stores/session'
import { computed, onScopeDispose, ref, toValue, watch } from 'vue'
import { useRoute } from 'vue-router'
import { readColumnWidths, validColumnWidths, writeColumnWidths } from '@/utils/columnWidthStorage'

export function useTableWidthScope(table, perView = true) {
  const route = useRoute()
  return computed(() => {
    const name = toValue(table)
    const view = toValue(perView)
    return name && [name, route?.name || '', view ? route?.params?.viewType || '' : '',
      view ? route?.query?.view || '' : ''].join(':')
  })
}

export function useColumnWidthPreferences(scope, previousScope) {
  const session = sessionStore()
  function storageKey(table) {
    return session.user && table ? JSON.stringify(['rutv-crm-column-widths', session.user, table]) : ''
  }
  const key = computed(() => storageKey(toValue(scope)))
  const previousKey = computed(() => storageKey(toValue(previousScope)))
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
    if (saved.value === null && key.value && previousKey.value && previousKey.value !== key.value) {
      const previous = readColumnWidths(storage(), previousKey.value)
      if (previous !== null) replaceWidths(previous)
    }
  }
  function storageChanged(event) {
    if ((event.key ?? event.detail) === key.value) load()
  }

  watch([key, previousKey], load, { immediate: true, flush: 'sync' })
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

  function removeWidth(column) {
    if (!Object.hasOwn(widths.value, column)) return
    const next = { ...widths.value }
    delete next[column]
    replaceWidths(next)
  }

  return { saved, widths, replaceWidths, setWidth, removeWidth }
}
