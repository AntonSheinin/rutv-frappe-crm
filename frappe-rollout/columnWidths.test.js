import { afterEach, expect, it, vi } from 'vitest'
import { createApp, defineComponent, effectScope, h, inject, nextTick, reactive } from 'vue'
import ListView from '../../node_modules/frappe-ui/experimental/ListView/ListView.vue'
import ListHeaderItem from '../../node_modules/frappe-ui/experimental/ListView/ListHeaderItem.vue'
import { useColumnWidthPreferences, useTableWidthScope } from '@/composables/useColumnWidthPreferences'
import { useTableColumnWidths } from '@/composables/useTableColumnWidths'

const session = reactive({ user: 'one@example.invalid' })
const route = reactive({ name: 'Deals', params: {}, query: {} })

vi.mock('@/stores/session', () => ({ sessionStore: () => session }))
vi.mock('vue-router', () => ({ useRoute: () => route }))

const cleanup = []
afterEach(() => {
  cleanup.splice(0).reverse().forEach((close) => close())
  localStorage.clear()
  session.user = 'one@example.invalid'
  route.name = 'Deals'
  route.params = {}
  route.query = {}
})

function pointer(target, type, x) {
  const event = new MouseEvent(type, { clientX: x, button: 0, bubbles: true })
  Object.defineProperties(event, { isPrimary: { value: true }, pointerId: { value: 1 } })
  target.dispatchEvent(event)
}

function mount(component) {
  const element = document.createElement('div')
  document.body.append(element)
  const app = createApp(component)
  app.mount(element)
  const close = () => { app.unmount(); element.remove() }
  cleanup.push(close)
  return { element, close: () => { cleanup.splice(cleanup.indexOf(close), 1); close() } }
}

function listPage(widthScope, widthPerView) {
  const item = { key: 'name', label: 'Name', width: '140px' }
  const header = defineComponent({ setup() {
    const list = inject('list')
    return () => h('div', [
      h(ListHeaderItem, { item }),
      h('span', { 'data-test': 'width' }, list.value.columns[0].width),
    ])
  } })
  return mount({ render: () => h(ListView, {
    columns: [item], rows: [], widthScope, widthPerView, rowKey: 'name', options: { resizeColumn: true },
  }, () => h(header)) })
}

const listScopes = [
  ['Deals', 'deals-list', true], ['Leads', 'leads-list', true],
  ['Contacts', 'contacts-list', true], ['Organizations', 'organizations-list', true],
  ['Tasks', 'tasks-list', true], ['CallLogs', 'calllogs-list', true],
  ['DataImports', 'dataimports-list', true], ['Contact', 'contact-deals-list', false],
  ['Organization', 'deals-list', false], ['Organization', 'contacts-list', false],
  ['Deal', 'linkeddocs-list', false], ['Settings', 'lead-sync-failure-logs', false],
  ...[
    'nonextstep', 'recentlyopened', 'topopendeals', 'tasks', 'teamreplieswaiting',
    'overdueandunassigned', 'teamoverview', 'records-leads', 'records-deals',
  ].map((widget) => ['Home', `home-${widget}`, false]),
]

it.each(listScopes)('restores resized columns on %s (%s) after remount', async (name, scope, perView) => {
  route.name = name
  const first = listPage(scope, perView)
  const handle = first.element.querySelector('.cursor-col-resize')
  handle.parentElement.getBoundingClientRect = () => ({ width: 140 })
  pointer(handle, 'pointerdown', 100)
  pointer(window, 'pointermove', 172)
  pointer(window, 'pointerup', 172)
  first.close()

  const second = listPage(scope, perView)
  expect(second.element.querySelector('[data-test=width]').textContent).toBe('212px')
  route.query = { view: 'another-view' }
  await nextTick()
  expect(second.element.querySelector('[data-test=width]').textContent).toBe(perView ? '140px' : '212px')
})

it.each([
  'child:CRM Deal:custom_payments',
  'child:CRM Deal:products',
  'child:CRM Deal:custom_deal_appointments',
  'child:CRM Lead:custom_customer_appointments',
  'child:Contact:custom_customer_appointments',
  'report:outstanding-balances',
  'setup:lead-import-preview',
])('restores a resized grid column after remount for %s', (scope) => {
  const table = () => mount(defineComponent({ setup() {
    const { tracks, resize } = useTableColumnWidths(scope, () => ['amount', 'payment_date'])
    return () => h('div', ['amount', 'payment_date'].map((key) => h('div', {
      'data-resize-column': key,
    }, [h('button', { onPointerdown: (event) => resize(key, event) }, tracks.value[key] || '')])))
  } }))
  const first = table()
  const cells = first.element.querySelectorAll('[data-resize-column]')
  cells[0].getBoundingClientRect = () => ({ width: 130 })
  cells[1].getBoundingClientRect = () => ({ width: 150 })
  pointer(cells[1].querySelector('button'), 'pointerdown', 100)
  pointer(window, 'pointermove', 132)
  pointer(window, 'pointerup', 132)
  first.close()
  expect([...table().element.querySelectorAll('button')].map((button) => button.textContent)).toEqual(['130px', '182px'])
})

it('keeps an embedded list width saved under its previous route', () => {
  route.name = 'Contact'
  route.query = { view: 'saved-contacts' }
  const scope = effectScope()
  cleanup.push(() => scope.stop())
  const previous = scope.run(() => useColumnWidthPreferences(useTableWidthScope('contact-deals-list')))
  previous.setWidth('name', '210px')
  expect(listPage('contact-deals-list', false).element.querySelector('[data-test=width]').textContent).toBe('210px')
  route.query = {}
  expect(listPage('contact-deals-list', false).element.querySelector('[data-test=width]').textContent).toBe('210px')
})

it('keeps preferences separate by user and handles a reset in the same tab', () => {
  const scope = effectScope()
  cleanup.push(() => scope.stop())
  const first = scope.run(() => useColumnWidthPreferences('same-table'))
  const second = scope.run(() => useColumnWidthPreferences('same-table'))
  first.setWidth('phone', '200px')
  expect(second.widths.value).toEqual({ phone: '200px' })
  session.user = 'two@example.invalid'
  expect(first.widths.value).toEqual({})
  session.user = 'one@example.invalid'
  expect(first.widths.value).toEqual({ phone: '200px' })
  second.setWidth('email', '180px')
  first.removeWidth('phone')
  expect(second.widths.value).toEqual({ email: '180px' })
  second.replaceWidths({})
  expect(first.widths.value).toEqual({})
})
