import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import vm from 'node:vm'

const [phoneScript, phoneControl, ...shells] = process.argv.slice(2)
const scriptUrl = '/assets/crm/rutv-zadarma-v4.js?v=deal-call-1'
for (const shell of shells) {
  const html = readFileSync(shell, 'utf8')
  assert.equal(html.split(scriptUrl).length, 2, shell)
}

const origin = 'https://crm.example.test'
const messages = []
const frame = { postMessage: (message, recipient) => messages.push({ ...message, recipient }) }
const element = () => ({
  style: {},
  setAttribute() {},
  addEventListener() {},
  append() {},
  prepend() {},
  contentWindow: frame,
})
const window = {
  location: { origin, pathname: '/crm/deals/example' },
  addEventListener() {},
  dispatchEvent() {},
  setInterval() {},
  setTimeout() { return 1 },
}
window.self = window.top = window
const context = vm.createContext({
  window,
  document: { createElement: element, getElementById: () => null, addEventListener() {}, body: element() },
  navigator: {},
  Event,
  async fetch(url) {
    assert.equal(url, '/api/method/rutv_crm_pipeline.zadarma.phone_available')
    return { ok: true, async json() { return { message: { enabled: true } } } }
  },
})

vm.runInContext(readFileSync(phoneScript, 'utf8'), context)
await new Promise((resolve) => setImmediate(resolve))
assert.ok(window.rutvZadarmaPhone)
const control = readFileSync(phoneControl, 'utf8')
assert.match(control, /@click\.stop="dial"/)
const dialHandler = control.match(/^function dial\(event\) \{[\s\S]*?^\}/m)?.[0]
assert.ok(dialHandler)
const phone = { value: window.rutvZadarmaPhone }
const deal = { name: 'example-deal', contact: 'example-contact' }
const number = '050-000-0000'
let intercepted = false
const event = { preventDefault() { intercepted = true } }
vm.runInNewContext(dialHandler + '\ndial(event)', { phone, props: { number, deal }, event })
assert.ok(intercepted)
assert.ok(phone.value.expanded)
assert.deepEqual(messages, [{ type: 'rutv-zadarma-dial', number: '+972500000000', deal, recipient: origin }])

const calls = []
const input = { value: '' }
const parent = { postMessage: (message) => calls.push(message.error) }
let onDial
let rejected = false
const iframeWindow = {
  parent,
  location: { origin },
  addEventListener(name, listener) { if (name === 'message') onDial = listener },
  zadarmaWidgetFn() {},
  zdrmWPhI: { status: 'wait', callNum() { calls.push(input.value) } },
}
vm.runInNewContext(readFileSync(phoneScript, 'utf8'), {
  window: iframeWindow,
  document: {
    getElementById(id) {
      if (id === 'rutv-zadarma-frame') return {}
      if (id === 'rutv-zadarma-state') return { remove() {} }
      if (id === 'zdrm-webphone-phonenumber-input') return input
      return null
    },
    querySelector: () => ({ content: 'test-csrf' }),
    createElement: () => ({}),
    head: { append: (script) => script.onload() },
  },
  MutationObserver: class { observe() {} },
  AbortSignal,
  async fetch(url, options) {
    if (url.endsWith('widget_key')) {
      return { ok: true, async json() { return { message: { key: 'test', sip: 'test' } } } }
    }
    assert.ok(url.endsWith('register_deal_dial'))
    assert.deepEqual(JSON.parse(options.body), { deal: deal.name, contact: deal.contact, number: '+972500000000' })
    assert.equal(options.headers['X-Frappe-CSRF-Token'], 'test-csrf')
    calls.push('registered')
    return { ok: !rejected, async json() { return {} } }
  },
})
await new Promise((resolve) => setImmediate(resolve))
const dialEvent = { source: parent, origin, data: messages[0] }
await onDial(dialEvent)
assert.deepEqual(calls, ['registered', '+972500000000', ''])
rejected = true
await onDial(dialEvent)
assert.deepEqual(calls.slice(3), ['registered', 'Could not link the call to this Deal. Try again.'])
console.log('Deal phone click registers the Deal and passes the number to the dialer.')
