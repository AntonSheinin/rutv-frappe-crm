from pathlib import Path


sidebar = Path("apps/crm/frontend/src/components/Layouts/AppSidebar.vue")
source = sidebar.read_text(encoding="utf-8")
old = "const links = getNavigationItems({ mobile: props.mobile })"
new = """const links = getNavigationItems({ mobile: props.mobile }).filter(
  (link) => link.route !== 'Organizations',
)"""
if source.count(old) != 1:
    raise RuntimeError("Expected one CRM sidebar navigation list")
sidebar.write_text(source.replace(old, new, 1), encoding="utf-8")
