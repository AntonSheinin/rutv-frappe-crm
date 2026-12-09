from pathlib import Path


def replace_once(path, old, new):
    source = path.read_text(encoding="utf-8")
    if source.count(old) != 1:
        raise RuntimeError(f"Expected one match in {path}: {old}")
    path.write_text(source.replace(old, new, 1), encoding="utf-8")


src = Path("apps/crm/frontend/src")
for doctype in ("Deal", "Lead"):
    replace_once(
        src / f"pages/{doctype}.vue",
        """            <template #prefix>
              <IndicatorIcon />
            </template>
          </Button>""",
        """            <template #prefix>
              <IndicatorIcon />
            </template>
            <span class="text-ink-gray-9">{{ statusLabel(doc.status) }}</span>
          </Button>""",
    )
    replace_once(
        src / f"components/ListViews/{doctype}sListView.vue",
        """            {{ getLabel(label, column) }}
          </span>""",
        """            <span class="text-ink-gray-9">{{ getLabel(label, column) }}</span>
          </span>""",
    )
