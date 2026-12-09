import { createApp, nextTick, reactive } from 'vue'
import { routeLocationKey } from 'vue-router'
import { call } from 'frappe-ui'
import router from '@/router'
import { useCRMCommands } from '@/components/CommandPalette/useCRMCommands'
import {
  closeCommandPalette,
  commandPaletteItems,
  commandPaletteQuery,
  openCommandPalette,
  runCommandPaletteItem,
} from '@/composables/useCommandPalette'

vi.mock('frappe-ui', () => ({ call: vi.fn() }))
vi.mock('@/router', () => ({ default: { push: vi.fn() } }))
vi.mock('@/stores/session', () => ({ sessionStore: () => ({ user: 'search-test' }) }))
vi.mock('@framework/ui/telemetry', () => ({ useTelemetry: () => ({ capture: vi.fn() }) }))

test('search menu contains only recent records or results ranked by the server', async () => {
  const contact = { doctype: 'Contact', name: 'CONTACT-001', title: 'Jane Sale', route: 'Contact' }
  const deal = { doctype: 'CRM Deal', name: 'DEAL-001', title: 'Jane Sale', route: 'Deal' }
  call.mockImplementation(async (_method, { query }) => query ? { matches: [deal, contact] } : { recent: [contact] })
  vi.useFakeTimers()
  const container = document.createElement('div')
  const app = createApp({ setup() { useCRMCommands(); return () => null } })
  app.provide(routeLocationKey, reactive({ name: 'Contact', params: { contactId: contact.name } }))
  app.mount(container)

  try {
    openCommandPalette()
    await nextTick()
    await vi.advanceTimersByTimeAsync(0)
    expect(commandPaletteItems.value.map((item) => item.group)).toEqual(['Recent'])

    commandPaletteQuery.value = 'Haifa 23 Main Street'
    await nextTick()
    await vi.advanceTimersByTimeAsync(180)
    expect(call).toHaveBeenLastCalledWith('rutv_crm_pipeline.record_search.search', {
      query: 'Haifa 23 Main Street', recent_names: '{}',
    })
    expect(commandPaletteItems.value.map((item) => item.group)).toEqual(['Deals', 'Contacts'])
    await runCommandPaletteItem(commandPaletteItems.value[0])
    expect(router.push).toHaveBeenCalledWith({ name: 'Deal', params: { dealId: deal.name } })
  } finally {
    closeCommandPalette()
    app.unmount()
    localStorage.clear()
    vi.useRealTimers()
  }
})
