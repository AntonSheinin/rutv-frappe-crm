from pathlib import Path


frontend = Path("apps/crm/frontend")
changes = {
    "src/utils/task.js": (
        (
            "short: { allDay: 'D MMM', timed: 'D MMM, hh:mm a' },",
            "short: { allDay: 'D MMM YYYY', timed: 'D MMM YYYY, hh:mm a' },",
        ),
    ),
    "src/components/ListViews/TasksListView.vue": (
        (
            '<div class="flex items-center gap-2 truncate text-base">\n'
            '            <div><CalendarIcon /></div>\n'
            '            <div class="truncate">',
            '<div class="flex items-center gap-2 text-base">\n'
            '            <div class="shrink-0"><CalendarIcon /></div>\n'
            '            <div class="whitespace-normal">',
        ),
    ),
    "src/components/Home/HomeCell.vue": (
        (
            'class="flex items-center gap-2 truncate text-base"',
            'class="flex items-center gap-2 text-base"',
        ),
        (
            '<div class="truncate">{{ formatTaskDue(row) }}</div>',
            '<div class="whitespace-normal">{{ formatTaskDue(row) }}</div>',
        ),
    ),
    "tests/unit/task.test.js": (
        (
            "it('shows all-day tasks without a time or timezone shift'",
            "it('shows the year on all-day and timed task due dates'",
        ),
        ("toBe('24 Oct')", "toBe('24 Oct 2026')"),
        ("'24 Oct, 12:30 am'", "'24 Oct 2026, 12:30 am'"),
    ),
}

for filename, replacements in changes.items():
    path = frontend / filename
    source = path.read_text(encoding="utf-8")
    for old, new in replacements:
        if source.count(old) != 1:
            raise RuntimeError(f"Expected one match in {path}: {old}")
        source = source.replace(old, new, 1)
    path.write_text(source, encoding="utf-8")
