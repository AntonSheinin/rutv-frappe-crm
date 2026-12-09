from pathlib import Path


src = Path("apps/crm/frontend/src")


def replace(path, before, after):
    source = path.read_text(encoding="utf-8")
    if source.count(before) != 1:
        raise RuntimeError(f"Unexpected source in {path}: {before}")
    path.write_text(source.replace(before, after, 1), encoding="utf-8")


for page in ("Deal", "MobileDeal"):
    path = src / "pages" / f"{page}.vue"
    replace(path, "import CommentIcon from '@/components/Icons/CommentIcon.vue'\n", "")
    replace(path, """    {
      name: 'Comments',
      value: 'comments',
      label: __('Comments'),
      iconLeft: CommentIcon,
    },
""", "")

replace(src / "pages/Deal.vue",
        "if (!['emails', 'comments', 'activities'].includes(activeTab.value)) {",
        "if (activeTab.value !== 'emails') {")

replace(src / "router.js", """  } else if (to.matched.length === 0) {
    next({ name: 'Invalid Page' })
""", """  } else if (to.matched.length === 0) {
    next({ name: 'Invalid Page' })
  } else if (to.name === 'Deal' && to.hash.split('/')[0] === '#comments') {
    const hash = '#activity' + to.hash.slice('#comments'.length)
    next({ name: to.name, params: to.params, query: to.query, hash, replace: true })
""")
