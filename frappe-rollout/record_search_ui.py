from pathlib import Path


src = Path("apps/crm/frontend/src")
changes = {
    "components/CommandPalette/CommandPalette.vue": (
        ("Search records or type a command...", "Search leads, contacts and deals…"),
        ("__('Type to search')", "__('Search by name, phone, email or address')"),
        (
            "  if (commandPaletteSearching.value) return __('Searching...')",
            "  if (commandPaletteSearching.value) return __('Searching...')\n"
            "  if (commandPaletteQuery.value.trim().length === 1) return __('Enter at least two characters')",
        ),
    ),
    "utils/recentRecords.js": (
        (
            "const RECENT_TYPES = { Lead: 'CRM Lead', Deal: 'CRM Deal' }",
            "const RECENT_TYPES = { Lead: 'CRM Lead', Deal: 'CRM Deal', Contact: 'Contact' }",
        ),
    ),
}

for filename, replacements in changes.items():
    path = src / filename
    source = path.read_text(encoding="utf-8")
    for old, new in replacements:
        if source.count(old) != 1:
            raise RuntimeError(f"Expected one match in {path}: {old}")
        source = source.replace(old, new, 1)
    path.write_text(source, encoding="utf-8")

test = src.parent / "tests/unit/recentRecords.test.js"
source = test.read_text(encoding="utf-8")
before = """  it('keeps the last opened leads and deals, newest first', () => {
    visit('Lead', 'L-1')
    visit('Deal', 'D-1')
    visit('Lead', 'L-1')
    visit('Contact', 'C-1')
    expect(readRecent('asha@example.com')).toEqual(["""
after = before.replace("leads and deals", "leads, contacts and deals") + "\n      { doctype: 'Contact', name: 'C-1' },"
if source.count(before) != 1:
    raise RuntimeError(f"Expected recent records assertion in {test}")
test.write_text(source.replace(before, after, 1), encoding="utf-8")
