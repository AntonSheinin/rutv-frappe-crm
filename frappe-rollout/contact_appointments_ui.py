from pathlib import Path


page = Path("apps/crm/frontend/src/pages/Contact.vue")
source = page.read_text(encoding="utf-8")
old = """        class="flex flex-1 flex-col justify-between overflow-hidden"
      >
        <ContactAppointments :contact="contact.doc" @saved="contact.reload()" />
        <SidePanelLayout
          :sections="parsedSections"
          doctype="Contact"
          :docname="contact.doc.name"
          @reload="sections.reload"
        />"""
new = """        class="flex min-h-0 flex-1 flex-col overflow-y-auto"
      >
        <SidePanelLayout
          class="shrink-0"
          :sections="parsedSections"
          doctype="Contact"
          :docname="contact.doc.name"
          @reload="sections.reload"
        />
        <ContactAppointments
          class="shrink-0 pb-3"
          :contact="contact.doc"
          @saved="contact.reload()"
        />"""
if source.count(old) != 1:
    raise RuntimeError("Expected one Contact sidebar with Appointments above its fields")
page.write_text(source.replace(old, new, 1), encoding="utf-8")
