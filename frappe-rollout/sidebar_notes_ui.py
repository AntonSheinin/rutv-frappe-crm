from pathlib import Path


sidebar = Path("apps/crm/frontend/src/components/Layouts/AppSidebar.vue")
source = sidebar.read_text(encoding="utf-8")
old = "(link) => link.route !== 'Organizations',"
new = "(link) => !['Organizations', 'Notes'].includes(link.route),"
if source.count(old) != 1:
    raise RuntimeError("Expected one CRM sidebar route filter")
sidebar.write_text(source.replace(old, new, 1), encoding="utf-8")
