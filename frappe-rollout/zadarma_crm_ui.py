from pathlib import Path


src = Path("apps/crm/frontend/src")


def edit(path, replacements):
    target = src / path
    content = target.read_text(encoding="utf-8")
    for before, after in replacements:
        if content.count(before) != 1:
            raise RuntimeError(f"{path}: expected one occurrence of {before!r}")
        content = content.replace(before, after, 1)
    target.write_text(content, encoding="utf-8")


for page in ("Leads", "Contacts", "Deals"):
    edit(f"pages/{page}.vue", [
        ("<script setup>", "<script setup>\nimport ZadarmaPhoneButton from '@/components/ZadarmaPhoneButton.vue'"),
        ("    <template #right-header>\n", "    <template #right-header>\n      <ZadarmaPhoneButton />\n"),
    ])

edit("components/SidePanelLayout.vue", [
    ("<script setup>", "<script setup>\nimport ZadarmaNumber from '@/components/ZadarmaNumber.vue'"),
    (
        'class="grid min-h-[28px] flex-1 items-center overflow-hidden text-base"\n                      >\n',
        'class="grid min-h-[28px] flex-1 items-center overflow-hidden text-base"\n                      >\n'
        '                        <ZadarmaNumber\n'
        '                          :number="zadarmaNumber(field)"\n'
        '                          :editable="!field.read_only"\n'
        '                        >\n',
    ),
    ('                      </div>\n                      <div class="ml-1">',
     '                        </ZadarmaNumber>\n                      </div>\n                      <div class="ml-1">'),
    (
        "const doc = computed(() => document.doc || {})",
        "const doc = computed(() => document.doc || {})\n\n"
        "function zadarmaNumber(field) {\n"
        "  if (props.preview || !['CRM Lead', 'CRM Deal', 'Contact'].includes(props.doctype)) return null\n"
        "  if (field.fieldtype === 'Phone' || field.options === 'Phone' || ['phone', 'mobile_no'].includes(field.fieldname)) {\n"
        "    return doc.value[field.fieldname]\n"
        "  }\n"
        "  return null\n"
        "}",
    ),
])

edit("components/DealContactDetails.vue", [
    ("<script setup>", "<script setup>\nimport ZadarmaNumber from '@/components/ZadarmaNumber.vue'"),
    (
        '      <div class="min-w-0 flex-1">\n',
        '      <div class="min-w-0 flex-1">\n'
        '        <ZadarmaNumber\n'
        "          :number=\"field.fieldname === 'mobile_no' ? contactDoc.doc.mobile_no : null\"\n"
        '          :editable="Boolean(contact.can_write)"\n'
        '        >\n',
    ),
    ("      </div>\n    </div>\n    <div\n      v-if=\"!visibleFields.length\"",
     "        </ZadarmaNumber>\n      </div>\n    </div>\n    <div\n      v-if=\"!visibleFields.length\""),
])
