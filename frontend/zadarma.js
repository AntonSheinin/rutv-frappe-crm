(() => {
  const endpoint = '/api/method/rutv_crm_pipeline.zadarma.'
  const scripts = [
    'https://my.zadarma.com/webphoneWebRTCWidget/v8/js/loader-phone-lib.js?v=17',
    'https://my.zadarma.com/webphoneWebRTCWidget/v8/js/loader-phone-fn.js?v=17',
  ]

  function dialNumber(value) {
    const compact = String(value ?? '').trim().replace(/[\s().-]/g, '')
    if (!/^\+?\d{3,15}$/.test(compact)) return ''
    if (compact.startsWith('00')) return '+' + compact.slice(2)
    if (/^972[2-9]\d{7,8}$/.test(compact)) return '+' + compact
    if (/^0[2-9]\d{7,8}$/.test(compact)) return '+972' + compact.slice(1)
    return compact
  }

  async function request(method, options = {}) {
    const reply = await fetch(endpoint + method, {
      cache: 'no-store', credentials: 'same-origin', ...options,
    })
    if (!reply.ok) throw Object.assign(new Error('Phone unavailable'), { status: reply.status })
    return (await reply.json()).message
  }

  function loadScript(url) {
    return new Promise((resolve, reject) => {
      const script = document.createElement('script')
      script.src = url
      script.onload = resolve
      script.onerror = reject
      document.head.append(script)
    })
  }

  function setupCallAudio() {
    const remoteView = document.getElementById('zdrm-webRTCRemoteView')
    if (!remoteView) return () => {}

    // The widget assigns its audio-only remote stream to this element by ID.
    // An audio element can play inline without the hidden video's visibility restrictions.
    const audio = document.createElement('audio')
    audio.id = remoteView.id
    audio.autoplay = true
    remoteView.replaceWith(audio)

    const enable = document.createElement('button')
    enable.type = 'button'
    enable.textContent = 'Enable call audio'
    enable.hidden = true
    Object.assign(enable.style, {
      position: 'fixed', top: '8px', left: '50%', transform: 'translateX(-50%)',
      color: '#fff', background: '#222', borderRadius: '8px',
      padding: '8px 12px', font: '14px system-ui', textAlign: 'center',
      maxWidth: 'calc(100% - 24px)', zIndex: '2147483647',
    })
    document.body.append(enable)
    let connection

    async function playCallAudio() {
      const stream = audio.srcObject
      if (!stream?.getAudioTracks().some((track) => track.readyState === 'live')) return
      try {
        audio.muted = false
        await audio.play()
        if (audio.srcObject === stream) enable.hidden = true
      } catch {
        if (audio.srcObject === stream && audio.paused) enable.hidden = false
      }
    }

    function attachReceiverAudio() {
      const tracks = connection?.getReceivers().map(({ track }) => track) || []
      const remote = tracks.find((track) => track?.kind === 'audio' && track.readyState === 'live' && !track.muted)
        || tracks.find((track) => track?.kind === 'audio' && track.readyState === 'live')
      const attached = audio.srcObject?.getAudioTracks() || []
      if (remote && !attached.includes(remote) && !attached.some((track) => track.readyState === 'live' && !track.muted)) {
        audio.srcObject = new MediaStream([remote])
        playCallAudio()
      }
    }

    audio.addEventListener('loadedmetadata', playCallAudio)
    audio.addEventListener('playing', () => { enable.hidden = true })
    enable.addEventListener('click', playCallAudio)
    return () => {
      const idle = window.zdrmWPhI?.status === 'wait'
      const session = !idle && window.zdrmWebPhone?.webCallSession
      const next = session?.connection
      if (next !== connection) {
        connection?.removeEventListener('track', attachReceiverAudio)
        connection = next
        connection?.addEventListener('track', attachReceiverAudio)
      }
      if (idle) {
        enable.hidden = true
        if (audio.srcObject) audio.srcObject = null
        return
      }
      if (connection && (session.isEstablished?.() || audio.srcObject)) attachReceiverAudio()
    }
  }

  async function startPhone() {
    const state = document.getElementById('rutv-zadarma-state')
    try {
      const csrf = document.querySelector('meta[name="csrf-token"]').content
      const { key, sip } = await request('widget_key', {
        method: 'POST', headers: { 'X-Frappe-CSRF-Token': csrf },
      })
      for (const url of scripts) await loadScript(url)
      const syncCallAudio = setupCallAudio()
      window.zadarmaWidgetFn(key, sip, 'square', 'en', true, "{left:'0px',bottom:'8px'}")
      state.remove()
      let preparingDial = false
      window.addEventListener('message', async (event) => {
        if (event.origin !== window.location.origin || event.source !== window.parent
            || event.data?.type !== 'rutv-zadarma-dial') return
        const number = dialNumber(event.data.number)
        const input = document.getElementById('zdrm-webphone-phonenumber-input')
        const widget = window.zdrmWPhI
        let error = ''
        if (!number || !input || typeof widget?.callNum !== 'function') {
          error = 'Phone is still connecting. Try again when the dial pad is ready.'
        } else if (preparingDial || widget.status !== 'wait' || input.disabled) {
          error = 'Finish the current call before dialing another number.'
        } else {
          preparingDial = true
          try {
            const deal = event.data.deal
            if (deal) {
              try {
                await request('register_deal_dial', {
                  method: 'POST',
                  headers: { 'X-Frappe-CSRF-Token': csrf, 'Content-Type': 'application/json' },
                  body: JSON.stringify({ deal: deal.name, contact: deal.contact, number }),
                  signal: AbortSignal.timeout(4500),
                })
              } catch {
                error = 'Could not link the call to this Deal. Try again.'
              }
            }
            if (!error && (widget.status !== 'wait' || input.disabled)) {
              error = 'Finish the current call before dialing another number.'
            }
            if (!error) {
              input.value = number
              widget.callNum()
            }
          } catch {
            error = 'Zadarma could not start the call.'
          } finally {
            preparingDial = false
          }
        }
        window.parent.postMessage({ type: 'rutv-zadarma-dial-result', error }, event.origin)
      })
      let ringing = false
      new MutationObserver(() => {
        syncCallAudio()
        const next = Boolean(document.querySelector('#zdrm-webphone-phonenumber-input.incoming'))
        if (next !== ringing) {
          ringing = next
          if (ringing) window.parent.postMessage('rutv-zadarma-ringing', window.location.origin)
        }
      }).observe(document.body, { subtree: true, childList: true, attributes: true, attributeFilter: ['class'] })
    } catch {
      state.textContent = 'Phone unavailable. '
      const retry = document.createElement('button')
      retry.type = 'button'
      retry.textContent = 'Retry'
      retry.addEventListener('click', () => window.location.reload())
      state.append(retry)
    }
  }

  function mountPhone() {
    const panel = document.createElement('section')
    panel.setAttribute('aria-label', 'Zadarma phone')
    Object.assign(panel.style, {
      position: 'fixed', left: '50%', bottom: '12px', transform: 'translateX(-50%)',
      zIndex: '60', display: 'grid', justifyItems: 'center', gap: '5px',
    })

    const toggle = document.createElement('button')
    toggle.type = 'button'
    toggle.textContent = 'Minimize phone'
    toggle.setAttribute('data-rutv-zadarma-minimize', '')
    Object.assign(toggle.style, {
      color: '#fff', background: '#222', borderRadius: '8px',
      padding: '8px 12px', font: 'inherit', cursor: 'pointer',
    })
    const feedback = document.createElement('p')
    feedback.setAttribute('role', 'status')
    Object.assign(feedback.style, {
      maxWidth: 'min(340px, calc(100vw - 24px))', color: '#fff',
      background: '#222', borderRadius: '8px', padding: '6px 10px',
    })
    feedback.hidden = true
    panel.append(feedback)
    panel.append(toggle)
    let frame
    let opened = false
    let releaseLock
    let connecting = false
    let disconnected = false
    let lastCheck = 0
    let heartbeat
    let dialTimeout

    function setExpanded(expanded) {
      opened = expanded
      toggle.hidden = !opened
      feedback.hidden = !opened || !feedback.textContent
      toggle.setAttribute('aria-expanded', String(opened))
      if (frame) {
        frame.style.position = opened ? 'static' : 'absolute'
        frame.style.visibility = opened ? 'visible' : 'hidden'
        frame.tabIndex = opened ? 0 : -1
      }
      window.dispatchEvent(new Event('rutv-zadarma-availability'))
    }

    function showFeedback(message) {
      feedback.textContent = message
      feedback.hidden = !opened || !message
    }

    function connect() {
      frame = document.createElement('iframe')
      frame.title = 'Zadarma browser phone'
      frame.allow = 'microphone; autoplay'
      frame.src = endpoint + 'phone_frame'
      Object.assign(frame.style, {
        border: '0', borderRadius: '8px', background: 'transparent',
        width: 'min(360px, calc(100vw - 24px))',
        height: 'min(510px, calc(100dvh - 70px))',
      })
      panel.prepend(frame)
      setExpanded(opened)
    }

    function start() {
      if (frame || connecting || disconnected) return
      if (!navigator.locks) return connect()
      connecting = true
      navigator.locks.request('rutv-zadarma-phone', { ifAvailable: true }, async (lock) => {
        connecting = false
        if (disconnected) return
        if (!lock) {
          showFeedback('The phone is open in another CRM tab.')
          return
        }
        connect()
        await new Promise((resolve) => { releaseLock = resolve })
      }).catch(() => {
        connecting = false
        showFeedback('Phone unavailable.')
      })
    }

    function dial(value, deal) {
      const number = dialNumber(value)
      if (!number || dialTimeout) return
      setExpanded(true)
      if (!frame) {
        showFeedback('Open the dial pad and try again once it is ready.')
        start()
        return
      }
      showFeedback('')
      dialTimeout = window.setTimeout(() => {
        dialTimeout = undefined
        showFeedback('Phone is still connecting. Try again when the dial pad is ready.')
      }, deal ? 6000 : 2000)
      frame.contentWindow.postMessage({ type: 'rutv-zadarma-dial', number, ...(deal && { deal }) }, window.location.origin)
    }

    function disconnect() {
      disconnected = true
      window.clearInterval(heartbeat)
      window.clearTimeout(dialTimeout)
      document.removeEventListener('visibilitychange', check)
      window.removeEventListener('message', onMessage)
      frame?.remove()
      frame = undefined
      releaseLock?.()
      panel.remove()
      delete window.rutvZadarmaPhone
      window.dispatchEvent(new Event('rutv-zadarma-availability'))
    }

    function onMessage(event) {
      if (event.origin !== window.location.origin || event.source !== frame?.contentWindow) return
      if (event.data === 'rutv-zadarma-ringing') {
        setExpanded(true)
      } else if (event.data?.type === 'rutv-zadarma-dial-result') {
        window.clearTimeout(dialTimeout)
        dialTimeout = undefined
        showFeedback(event.data.error || '')
      }
    }

    async function check() {
      if (Date.now() - lastCheck < 5000) return
      lastCheck = Date.now()
      try {
        if (!(await request('phone_available')).enabled) disconnect()
      } catch (error) {
        // A network interruption can be temporary. The frame may still have audio.
        if ([401, 403].includes(error.status)) disconnect()
      }
    }

    toggle.addEventListener('click', () => setExpanded(false))
    window.addEventListener('message', onMessage)
    document.addEventListener('visibilitychange', check)
    heartbeat = window.setInterval(check, 30000)
    setExpanded(false)
    document.body.append(panel)
    window.rutvZadarmaPhone = {
      get expanded() {
        return opened
      },
      toggle() {
        setExpanded(!opened)
        if (opened) start()
      },
      canDial: (number) => Boolean(dialNumber(number)),
      dial,
    }
    window.dispatchEvent(new Event('rutv-zadarma-availability'))
    start()
  }

  if (document.getElementById('rutv-zadarma-frame')) {
    startPhone()
  } else if (window.self === window.top && /^\/crm(?:\/|$)/.test(window.location.pathname)) {
    request('phone_available').then(({ enabled }) => {
      if (enabled) mountPhone()
    }).catch(() => {})
  }
})()
