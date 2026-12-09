import { createApp, h, nextTick } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import TaskTab from '@/components/Activities/TaskTab.vue'
import ContactDeals from '@/components/ContactDeals.vue'

const mocks = vi.hoisted(() => ({
  call: vi.fn(),
  contactQuery: vi.fn(),
  user: 'first@example.com',
}))

vi.mock('@/stores/session', () => ({ sessionStore: () => ({ user: mocks.user }) }))
vi.mock('@/composables/useDealRows', () => ({ useDealRows: () => () => [] }))
vi.mock('@/composables/useColumnWidthPreferences', () => ({
  useColumnWidthPreferences: () => ({ removeWidth() {}, replaceWidths() {} }),
  useTableWidthScope: () => '',
}))
vi.mock('@/components/Activities/TaskArea.vue', () => ({ default: { render: () => null } }))
vi.mock('@/components/ColumnSettings.vue', () => ({ default: { render: () => null } }))
vi.mock('@/components/ListViews/DealsListView.vue', () => ({ default: { render: () => null } }))
vi.mock('@/components/ListViews/EmptyState.vue', () => ({ default: { render: () => null } }))
vi.mock('frappe-ui', () => ({
  call: mocks.call,
  LoadingIndicator: { render: () => null },
  createResource(options) {
    const query = () => {
      const params = options.makeParams()
      mocks.contactQuery(params)
      return params
    }
    return {
      data: { data: [], columns: [], rows: [] },
      params: query(),
      reload() { this.params = query() },
    }
  },
}))
vi.mock('@/components/Filter.vue', () => ({
  default: {
    props: ['modelValue'],
    emits: ['update'],
    render() {
      return h('button', {
        'data-testid': 'filter',
        onClick: () => this.$emit('update', { status: ['=', 'Open'] }),
      }, JSON.stringify(this.modelValue.params?.filters || {}))
    },
  },
}))
vi.mock('@/components/SortBy.vue', () => ({
  default: {
    props: ['modelValue', 'doctype'],
    emits: ['update'],
    render() {
      return h('button', {
        'data-testid': 'sort',
        onClick: () => this.$emit('update', 'creation asc'),
      }, this.modelValue.params?.order_by)
    },
  },
}))

const apps = new Set()

function open(Component, props) {
  const container = document.createElement('div')
  const app = createApp({ render: () => h(Component, props) })
  app.config.globalProperties.__ = (value) => value
  app.component('ErrorMessage', { render: () => null })
  app.mount(container)
  apps.add(app)
  return {
    button: (name) => container.querySelector(`[data-testid="${name}"]`),
    close() {
      app.unmount()
      apps.delete(app)
    },
  }
}

beforeEach(() => {
  vi.clearAllMocks()
  localStorage.clear()
  sessionStorage.clear()
  mocks.user = 'first@example.com'
  mocks.call.mockResolvedValue([])
})

afterEach(() => {
  for (const app of apps) app.unmount()
  apps.clear()
})

describe('record list preferences', () => {
  it('shows and applies stored task preferences on a second record using only that record’s tasks', async () => {
    const first = open(TaskTab, { tasks: [{ name: 'first-task' }], modalRef: {} })
    first.button('filter').click()
    first.button('sort').click()
    await nextTick()
    first.close()
    const second = open(TaskTab, { tasks: [{ name: 'second-task' }], modalRef: {} })
    expect(second.button('filter').textContent).toContain('Open')
    expect(second.button('sort').textContent).toBe('creation asc')
    expect(mocks.call).toHaveBeenLastCalledWith('frappe.client.get_list', expect.objectContaining({
      filters: [['name', 'in', ['second-task']], ['status', '=', 'Open']],
      order_by: 'creation asc',
    }))
  })

  it('uses the same Deal filters and sorting for different Contacts while keeping their record scope', async () => {
    const first = open(ContactDeals, { contact: 'first-contact' })
    first.button('filter').click()
    first.button('sort').click()
    await nextTick()
    first.close()
    const second = open(ContactDeals, { contact: 'second-contact' })
    expect(second.button('filter').textContent).toContain('Open')
    expect(second.button('sort').textContent).toBe('creation asc')
    expect(mocks.contactQuery).toHaveBeenLastCalledWith(expect.objectContaining({
      contact: 'second-contact',
      filters: { status: ['=', 'Open'] },
      order_by: 'creation asc',
    }))
    second.close()
    mocks.user = 'second@example.com'
    open(ContactDeals, { contact: 'second-contact' })
    expect(mocks.contactQuery).toHaveBeenLastCalledWith(expect.objectContaining({
      filters: {},
      order_by: 'modified desc',
    }))
  })

  it('carries a previously saved Contact filter forward when initializing the shared preference', () => {
    sessionStorage.setItem(
      'rutv:contact-deals:filters:first@example.com:first-contact',
      JSON.stringify({ status: 'Open' }),
    )
    open(ContactDeals, { contact: 'first-contact' }).close()
    open(ContactDeals, { contact: 'second-contact' })
    expect(mocks.contactQuery).toHaveBeenLastCalledWith(expect.objectContaining({
      contact: 'second-contact',
      filters: { status: 'Open' },
    }))
  })
})
