from pathlib import Path

path = Path("apps/crm/frontend/src/components/FieldLayout/FieldLayout.vue")
source = path.read_text(encoding="utf-8")
before = 'class="border-t border-outline-elevation-2 mt-5 pt-5 text-lg font-medium"'
after = 'class="border-t border-outline-elevation-2 mt-5 pt-5 text-lg font-medium text-ink-gray-9"'
assert source.count(before) == 1
path.write_text(source.replace(before, after, 1), encoding="utf-8")
