from pathlib import Path


frontend = Path("apps/crm/frontend")


def replace_once(path, old, new):
    source = path.read_text(encoding="utf-8")
    if source.count(old) != 1:
        raise ValueError(f"Unexpected source in {path}: {old}")
    path.write_text(source.replace(old, new, 1), encoding="utf-8")


router = frontend / "src/router.js"
replace_once(router, """  } else if (['Deal', 'Lead'].includes(to.name) && !to.hash) {
    let storageKey = to.name === 'Deal' ? 'lastDealTab' : 'lastLeadTab'
    const activeTab = localStorage.getItem(storageKey) || 'activity'
    const hash = '#' + activeTab
    next({ ...to, hash })
""", "")

for doctype in ("Deal", "Lead"):
    for prefix in ("", "Mobile"):
        replace_once(frontend / f"src/pages/{prefix}{doctype}.vue",
                     f"useActiveTabManager(tabs, 'last{doctype}Tab')", "useActiveTabManager(tabs)")

manager = frontend / "src/composables/useActiveTabManager.js"
replace_once(manager, "import { useDebounceFn, useStorage } from '@vueuse/core'\n", "")
replace_once(manager, """export function useActiveTabManager(tabs, storageKey) {
  const lastVisitedTab = useStorage(storageKey, 'activity')
""", """export function useActiveTabManager(tabs) {
""")
source = manager.read_text(encoding="utf-8")
before = source.index("  const preserveLastVisitedTab")
after = source.index("  function hasTab", before)
manager.write_text(source[:before] + source[after:], encoding="utf-8")
source = manager.read_text(encoding="utf-8")
before = source.index("  function firstTab()")
after = source.index("  return { activeTab, changeTabTo }", before)
manager.write_text(source[:before] + """  function getActiveTab() {
    const requestedTab = parseActivityHash(route.hash).tab
    if (hasTab(requestedTab)) return requestedTab
    if (!requestedTab && hasTab('data')) return 'data'
    return tabs.value?.[0]?.value
  }

  const activeTab = ref(getActiveTab())

  watch(activeTab, (tabName) => {
    if (!hasTab(tabName) || tabName === getActiveTab()) return
    router.push({ ...route, hash: '#' + tabName })
  })

  watch([() => route.hash, tabs], () => {
    activeTab.value = getActiveTab()
  })

""" + source[after:], encoding="utf-8")

test = frontend / "tests/unit/useActiveTabManager.test.js"
replace_once(test, """    localStorage.setItem('lastDealTab', 'comments')
    const { activeTab } = useActiveTabManager(
      computed(() => []),
      'lastDealTab',
    )
""", """    const { activeTab } = useActiveTabManager(computed(() => []))
""")
source = test.read_text(encoding="utf-8").replace("useActiveTabManager(tabs, 'lastDealTab')", "useActiveTabManager(tabs)")
test.write_text(source + """
describe('default record tab', () => {
  const tabs = computed(() => [
    { value: 'activity' },
    { value: 'data' },
    { value: 'tasks' },
  ])

  it('opens Data even if another tab was previously stored', () => {
    localStorage.setItem('lastDealTab', 'tasks')
    localStorage.setItem('lastLeadTab', 'activity')
    expect(useActiveTabManager(tabs).activeTab.value).toBe('data')
    expect(push).not.toHaveBeenCalled()
  })

  it('honors explicit task links and returns to Data on the plain route', async () => {
    route.hash = '#tasks'
    const { activeTab } = useActiveTabManager(tabs)
    expect(activeTab.value).toBe('tasks')
    route.hash = ''
    await nextTick()
    expect(activeTab.value).toBe('data')
    expect(push).not.toHaveBeenCalled()
  })
})
""", encoding="utf-8")
