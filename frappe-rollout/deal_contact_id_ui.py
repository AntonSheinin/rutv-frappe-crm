from pathlib import Path


path = Path("apps/crm/frontend/src/components/DealContactDetails.vue")
source = path.read_text(encoding="utf-8")

row = '''    <div
      v-if="contact.identity_document_number"
      class="flex items-center gap-1 pl-1"
    >
      <IdCardIcon class="h-4 w-4 shrink-0" aria-hidden="true" />
      <div class="min-w-0 flex-1 px-2.5 py-1.5">
        <span class="mr-2 text-ink-gray-5">{{ __('ID Number') }}</span>
        <bdi>{{ contact.identity_document_number }}</bdi>
      </div>
    </div>
'''

for old, new in (
    ('    <div\n      v-for="field in visibleFields"', row + '    <div\n      v-for="field in visibleFields"'),
    ("import MapPinIcon from '~icons/lucide/map-pin'", "import IdCardIcon from '~icons/lucide/id-card'\nimport MapPinIcon from '~icons/lucide/map-pin'"),
    ('!visibleFields.length && !contact.phone && !contactAddress',
     '!visibleFields.length && !contact.identity_document_number && !contact.phone && !contactAddress'),
):
    if source.count(old) != 1:
        raise RuntimeError(f"Unexpected Contact Details component: {old}")
    source = source.replace(old, new)

path.write_text(source, encoding="utf-8")
