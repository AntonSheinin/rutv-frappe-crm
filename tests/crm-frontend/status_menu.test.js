import { createApp, h, nextTick, ref } from 'vue'
import { createPinia } from 'pinia'
import { expect, test, vi } from 'vitest'
import { routerKey } from 'vue-router'
import Dropdown from '../../node_modules/frappe-ui/src/components/Dropdown/Dropdown.vue'
import { statusesStore } from '@/stores/statuses'

vi.mock('@/utils', () => ({ parseColor: (color) => color, isTranslatable: () => false }))
vi.mock('@framework/ui/telemetry', () => ({ useTelemetry: () => ({ capture: vi.fn() }) }))
vi.mock('frappe-ui', () => ({
  createListResource({ doctype, transform }) {
    const nextStatus = {
      'CRM Deal Status': 'On Trial',
      'CRM Lead Status': 'Contacted',
    }[doctype]
    return { data: transform(nextStatus ? [{ name: nextStatus, color: 'text-green-600' }] : []) }
  },
}))

test.each([
  ['deal', 'On Trial'],
  ['lead', 'Contacted'],
])('%s status menu invokes its handler when the colored option is clicked', async (doctype, status) => {
  const triggerStatusChange = vi.fn()
  const open = ref(true)
  const container = document.createElement('div')
  document.body.append(container)
  const app = createApp({
    setup() {
      const { statusOptions } = statusesStore()
      const options = statusOptions(doctype, [status], triggerStatusChange)
      return () => h(Dropdown, {
        options,
        open: open.value,
        'onUpdate:open': (value) => { open.value = value },
      }, { default: () => h('button', 'Status') })
    },
  })
  app.provide(routerKey, {}).use(createPinia()).mount(container)

  try {
    await nextTick()
    const menu = document.querySelector('[role="menu"]')
    expect(menu).not.toBeNull()
    const label = [...menu.querySelectorAll('span')].find((item) => item.textContent === status)
    expect(label).toBeDefined()
    const item = label.closest('[role="menuitem"]')
    expect(item).not.toBeNull()
    label.dispatchEvent(new PointerEvent('pointermove', { bubbles: true, pointerType: 'mouse' }))
    await nextTick()
    await nextTick()
    expect(label.isConnected).toBe(true)
    label.click()
    expect(triggerStatusChange).toHaveBeenCalledExactlyOnceWith(status)
    await nextTick()
    expect(open.value).toBe(false)
  } finally {
    app.unmount()
    container.remove()
  }
})
