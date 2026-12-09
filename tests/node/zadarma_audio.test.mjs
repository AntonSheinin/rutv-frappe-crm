import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { setImmediate } from 'node:timers/promises'
import vm from 'node:vm'
import test from 'node:test'

test('the phone retries blocked playback and attaches the receiver track', async () => {
  const code = readFileSync(new URL('../../frontend/zadarma.js', import.meta.url), 'utf8')
  const state = { remove() {} }
  let replacement
  const buttons = []
  let observeCall
  let widgetStarted = false
  const remoteVideo = {
    id: 'zdrm-webRTCRemoteView',
    replaceWith(element) { replacement = element },
  }
  function element(tagName) {
    return Object.assign(new EventTarget(), { tagName, style: {} })
  }
  const audio = Object.assign(element('audio'), { paused: true, muted: true })
  const document = {
    getElementById: (id) => ({
      'rutv-zadarma-frame': {},
      'rutv-zadarma-state': state,
      'zdrm-webRTCRemoteView': replacement || remoteVideo,
    })[id],
    querySelector: (selector) => selector.startsWith('meta') ? { content: '' } : null,
    createElement: (tag) => tag === 'audio' ? audio : element(tag),
    head: { append: (script) => script.onload() },
    body: { append: (child) => buttons.push(child) },
  }
  const window = {
    addEventListener() {},
    zdrmWPhI: { status: 'call' },
    zadarmaWidgetFn() { widgetStarted = true },
  }
  vm.runInNewContext(code, {
    document,
    window,
    fetch: async () => ({ ok: true, json: async () => ({ message: {} }) }),
    MediaStream: class {
      constructor(tracks) { this.tracks = tracks }
      getAudioTracks() { return this.tracks }
    },
    MutationObserver: class {
      constructor(callback) { observeCall = callback }
      observe() {}
    },
  })
  await setImmediate()
  assert.deepEqual(buttons.map((button) => button.textContent), ['Enable call audio'])
  const [button] = buttons

  assert.equal(widgetStarted, true)
  assert.equal(replacement, audio)
  assert.equal(audio.id, remoteVideo.id)
  assert.equal(audio.autoplay, true)
  assert.equal(button.hidden, true)

  audio.srcObject = { getAudioTracks: () => [{ readyState: 'live' }] }
  audio.play = async () => { throw new DOMException('Playback blocked', 'NotAllowedError') }
  audio.dispatchEvent(new Event('loadedmetadata'))
  await setImmediate()
  assert.equal(audio.muted, false)
  assert.equal(button.hidden, false)

  let played = false
  audio.play = async () => { played = true }
  button.dispatchEvent(new Event('click'))
  assert.equal(played, true)
  await setImmediate()
  assert.equal(button.hidden, true)

  const track = { kind: 'audio', readyState: 'live', muted: false }
  const peer = Object.assign(new EventTarget(), {
    getReceivers: () => [{ track }],
  })
  audio.srcObject = null
  audio.volume = 1
  audio.paused = false
  window.zdrmWebPhone = { webCallSession: { connection: peer, isEstablished: () => true } }
  observeCall()
  assert.equal(audio.srcObject.getAudioTracks()[0], track)

  window.zdrmWPhI.status = 'wait'
  observeCall()
  assert.equal(audio.srcObject, null)
  assert.equal(button.hidden, true)
  peer.dispatchEvent(new Event('track'))
  assert.equal(audio.srcObject, null)
})
