from pathlib import Path

path = Path("apps/crm/frontend/src/components/Modals/ContactModal.vue")
source = path.read_text(encoding="utf-8")
for before, after in (
    (""":size="'xl'" bare>""", """:size="'3xl'" bare>"""),
    ("['QuickEntry-rutv-layout-v2', 'Contact']", "['QuickEntry-rutv-layout-v3', 'Contact']"),
):
    assert source.count(before) == 1, before
    source = source.replace(before, after, 1)
path.write_text(source, encoding="utf-8")
