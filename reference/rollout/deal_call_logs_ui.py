from pathlib import Path


src = Path("apps/crm/frontend/src")


def replace(path, before, after):
    source = path.read_text(encoding="utf-8")
    if source.count(before) != 1:
        raise RuntimeError(f"Unexpected source in {path}: {before}")
    path.write_text(source.replace(before, after, 1), encoding="utf-8")


for page, indent in (("Deal", " " * 22), ("MobileDeal", " " * 26)):
    replace(src / f"pages/{page}.vue", f'{indent}:reload="reloadContactDetails"',
            f'{indent}:deal-id="dealId"\n{indent}:reload="reloadContactDetails"')

mobile = src / "pages/MobileDeal.vue"
replace(mobile, "import { callEnabled } from '@/composables/telephony'\n", "")
replace(mobile, "      condition: () => callEnabled.value,\n", "")

details = src / "components/DealContactDetails.vue"
replace(details, "  contact: { type: Object, required: true },",
        "  contact: { type: Object, required: true },\n  dealId: { type: String, required: true },")
replace(details, "const contactAddress = computed(() =>",
        "const dialDeal = computed(() => ({ name: props.dealId, contact: props.contact.name }))\n\n"
        "const contactAddress = computed(() =>")
replace(details, '          :number="field.fieldname',
        '          :deal="dialDeal"\n          :number="field.fieldname')
replace(details, '<ZadarmaNumber :number="contact.phone">',
        '<ZadarmaNumber :number="contact.phone" :deal="dialDeal">')

number = src / "components/ZadarmaNumber.vue"
replace(number, "  editable: { type: Boolean, default: false },",
        "  editable: { type: Boolean, default: false },\n  deal: { type: Object, default: null },")
replace(number, "phone.value.dial(props.number)", "phone.value.dial(props.number, props.deal)")

activities = src / "components/Activities/Activities.vue"
replace(activities,
        "  if (key !== 'comments' && key !== 'communications') return",
        "  if (!['comments', 'communications', 'call_logs'].includes(key)) return")
replace(activities, "  all_activities.reload()\n  _document.reload()\n}\n\nfunction sendTemplate",
        "  all_activities.reload()\n  if (key !== 'call_logs') _document.reload()\n}\n\nfunction sendTemplate")
