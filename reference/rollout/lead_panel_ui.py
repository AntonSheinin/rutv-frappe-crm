from pathlib import Path


page = Path("apps/crm/frontend/src/pages/Lead.vue")
source = page.read_text(encoding="utf-8")
header = """      <div
        class="flex h-[45px] cursor-copy items-center border-b px-5 py-2.5 text-lg-medium text-ink-gray-9"
        @click="copyToClipboard(leadId)"
      >
        {{ __(leadId) }}
      </div>
"""
if source.count(header) != 1:
    raise ValueError(f"Expected one Lead ID header in {page}")
source = source.replace(header, "", 1)

clipboard_import = "  copyToClipboard,\n"
if source.count("copyToClipboard") == 1 and clipboard_import in source:
    source = source.replace(clipboard_import, "", 1)
page.write_text(source, encoding="utf-8")
