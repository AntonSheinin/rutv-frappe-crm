(() => {
  const root = document.documentElement
  const themeColor = document.querySelector('meta[name="theme-color"]')
  const systemDark = window.matchMedia('(prefers-color-scheme: dark)')

  function paint(scheme) {
    const dark = scheme === 'dark'
    const color = dark ? '#171717' : '#ffffff'
    root.style.colorScheme = scheme
    root.style.setProperty('--rutv-window-color', color)
    themeColor.content = root.hasAttribute('data-rutv-starting') ? '#ffffff' : color
  }

  function applyPreference() {
    let preference
    try { preference = localStorage.getItem('theme') } catch {}
    const scheme = preference === 'dark' || preference === 'light'
      ? preference
      : systemDark.matches ? 'dark' : 'light'
    root.dataset.theme = scheme
    paint(scheme)
  }

  applyPreference()
  systemDark.addEventListener('change', applyPreference)
  new MutationObserver(() => {
    paint(root.dataset.theme === 'dark' ? 'dark' : 'light')
  }).observe(root, { attributeFilter: ['data-theme'] })

  if (root.hasAttribute('data-rutv-starting')) {
    document.addEventListener('DOMContentLoaded', () => {
      const app = document.getElementById('app')
      const observer = new MutationObserver(finishStartup)

      function finishStartup() {
        if (app.firstElementChild?.id === 'rutv-startup') return
        root.removeAttribute('data-rutv-starting')
        paint(root.dataset.theme === 'dark' ? 'dark' : 'light')
        observer.disconnect()
      }

      observer.observe(app, { childList: true })
      finishStartup()
    }, { once: true })
  }
})()
