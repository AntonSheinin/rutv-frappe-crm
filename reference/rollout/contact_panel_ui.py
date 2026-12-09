from pathlib import Path
import re


page = Path("apps/crm/frontend/src/pages/Contact.vue")
source = page.read_text(encoding="utf-8")
old_shell = '  <div v-if="contact.doc" ref="parentRef" class="flex h-full">'
old_sidebar = '''    <Resizer
      v-if="contact.doc"
      :parent="$refs.parentRef"
      class="flex h-full flex-col overflow-hidden border-r"
    >'''
layout = re.compile(
    rf"({re.escape(old_shell)}\n)({re.escape(old_sidebar)}.*?\n    </Resizer>\n)(    <Tabs\n.*?\n    </Tabs>\n)",
    re.DOTALL,
)
if len(layout.findall(source)) != 1:
    raise RuntimeError("Expected one Contact details panel followed by its tabs")

new_shell = '  <div v-if="contact.doc" class="flex h-full overflow-hidden">\n'
new_sidebar = '    <Resizer side="right" class="flex h-full flex-col overflow-hidden border-l">'


def move_sidebar(match):
    _, sidebar, tabs = match.groups()
    return new_shell + tabs + sidebar.replace(old_sidebar, new_sidebar, 1)


page.write_text(layout.sub(move_sidebar, source, count=1), encoding="utf-8")
