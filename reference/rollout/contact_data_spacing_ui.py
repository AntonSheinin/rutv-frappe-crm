from pathlib import Path


pages = Path("apps/crm/frontend/src/pages")
for component, padding in (("Contact", "px-5"), ("MobileContact", "px-4")):
    page = pages / f"{component}.vue"
    source = page.read_text(encoding="utf-8")
    old = f"""        <DataFields v-if="tab.value === 'data'" doctype="Contact" :docname="contact.doc.name" class="{padding}" />"""
    new = """        <div
          v-if="tab.value === 'data'"
          class="flex h-full min-h-0 flex-col overflow-hidden px-3 sm:px-10"
        >
          <DataFields doctype="Contact" :docname="contact.doc.name" />
        </div>"""
    if source.count(old) != 1:
        raise RuntimeError(f"Expected one Contact Data tab in {page}")
    page.write_text(source.replace(old, new, 1), encoding="utf-8")
