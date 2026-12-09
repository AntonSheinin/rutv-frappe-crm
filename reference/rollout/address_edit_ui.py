from pathlib import Path


def edit(path, replacements):
    path = Path("apps/crm/frontend/src/components") / path
    source = path.read_text(encoding="utf-8")
    for original, updated in replacements:
        if source.count(original) != 1:
            raise RuntimeError(f"Expected one matching section in {path}: {original!r}")
        source = source.replace(original, updated, 1)
    path.write_text(source, encoding="utf-8")


edit("Controls/Link.vue", [
    (
        '      :selected-label="addressLabel"\n',
        '      :selected-label="addressLabel"\n'
        '      :selected-action="canEditAddress ? editAddress : undefined"\n'
        '      :selected-action-label="__(\'Edit address\')"\n'
        '      :options-action-label="__(\'Choose another address\')"\n',
    ),
    (
        "const addressModal = useDoctypeModal()\n",
        """const addressModal = useDoctypeModal()
const canEditAddress = computed(() => {
  const address = addressLinks.data?.selected
  return isAddress.value && address?.can_write && address.value === value.value
})

function editAddress() {
  if (!canEditAddress.value) return
  addressModal.showModal({ doctype: 'Address', name: value.value })
}
""",
    ),
])

edit("frappe-ui/Autocomplete.vue", [
    (
        '          <div class="w-full">\n            <button',
        """          <div
            v-if="selectedAction && selectedValue && !disabled"
            class="flex items-center !p-0"
            :class="inputClasses"
          >
            <button
              :id="buttonId"
              type="button"
              class="flex min-w-0 flex-1 items-center gap-1 px-2 text-left hover:underline"
              :aria-label="selectedActionLabel"
              :title="selectedActionLabel"
              @click.stop="close(); selectedAction()"
            >
              <slot name="prefix" />
              <span class="truncate">{{ selectedLabel ?? displayValue(selectedValue) }}</span>
            </button>
            <button
              type="button"
              class="flex h-full shrink-0 items-center px-2 text-ink-gray-5"
              :aria-label="optionsActionLabel"
              :aria-expanded="showOptions"
              :title="optionsActionLabel"
              @click.stop="togglePopover"
            >
              <span class="lucide-chevron-down h-4 w-4" aria-hidden="true" />
            </button>
          </div>
          <div v-else class="w-full">
            <button""",
    ),
    (
        "  selectedLabel: String,\n",
        "  selectedLabel: String,\n"
        "  selectedAction: Function,\n"
        "  selectedActionLabel: String,\n"
        "  optionsActionLabel: String,\n",
    ),
])

edit("Modals/DoctypeModal.vue", [
    ('v-if="layout.data"', 'v-if="layout.data && ready"'),
    (
        ':loading="editMode ? document.save.loading : create.loading"',
        ':loading="editMode ? document.save.loading : _create.loading"\n'
        '            :disabled="!ready"',
    ),
    (
        "const editMode = computed(() => Boolean(document.doc?.name))",
        "const editMode = computed(() => Boolean(props.docname))\n"
        "const refreshingAddress = ref(props.doctype === 'Address' && editMode.value && Boolean(document.doc?.name))\n"
        "const ready = computed(() => !editMode.value || (\n"
        "  !refreshingAddress.value && document.doc?.name === props.docname\n"
        "))",
    ),
    (
        "  await nextTick()\n  if (editMode.value) update()",
        "  await nextTick()\n  if (!ready.value) return\n  if (editMode.value) update()",
    ),
    (
        "onMounted(async () => {\n  document.doc = {",
        "onMounted(async () => {\n"
        "  if (refreshingAddress.value) {\n"
        "    try {\n"
        "      await document.reload()\n"
        "      refreshingAddress.value = false\n"
        "    } catch (err) {\n"
        "      error.value = err.messages?.[0] || __('Could not load address')\n"
        "      return\n"
        "    }\n"
        "  }\n"
        "  document.doc = {",
    ),
])
