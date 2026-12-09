from pathlib import Path


def replace(path, original, replacement, count=1):
    source = path.read_text(encoding="utf-8")
    if source.count(original) != count:
        raise RuntimeError(f"Unexpected task default in {path}")
    path.write_text(source.replace(original, replacement), encoding="utf-8")


crm = Path("apps/crm")
src = crm / "frontend/src"
for path, count in (
    ("pages/Tasks.vue", 1),
    ("components/Telephony/TaskPanel.vue", 1),
    ("components/Telephony/ExotelCallUI.vue", 2),
    ("components/Modals/CallLogDetailModal.vue", 1),
):
    replace(src / path, "status: 'Backlog'", "status: 'Todo'", count)

replace(crm / "crm/fcrm/doctype/crm_task/crm_task.json", '   "fieldname": "status",',
        '   "default": "Todo",\n   "fieldname": "status",')
