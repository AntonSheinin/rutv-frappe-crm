from pathlib import Path


router = Path("apps/crm/frontend/src/router.js")
source = router.read_text(encoding="utf-8")
original = "  {\n    path: '/deals/:dealId',"
if source.count(original) != 1:
    raise RuntimeError("The deal detail route has changed")
router.write_text(source.replace(original, """  {
    path: '/reports/outstanding-balances/:viewType?',
    name: 'OutstandingBalances',
    component: () => import('@/pages/OutstandingBalances.vue'),
  },
  {
    path: '/deals/:dealId',"""), encoding="utf-8")
