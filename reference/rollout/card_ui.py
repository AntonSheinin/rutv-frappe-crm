from pathlib import Path

path = Path("apps/crm/frontend/src/components/FieldLayout/FieldLayout.vue")
source = path.read_text()
line = '            <Section v-else :section="section" :data-name="section.name" />'
assert source.count(line) == 1
source = source.replace(line, line + """
            <CardVault
              v-if="doctype === 'CRM Deal' && !preview && section.name === 'rutv_payment_0'
                && !section.hidden && data.name && !data.__newDocument && data.custom_credit_card_payment"
              :key="data.name" :deal="data.name" :balance="data.custom_outstanding_balance"
            />""")
source = source.replace("import Section from", "import CardVault from '@/components/CardVault.vue'\nimport Section from", 1)
path.write_text(source)
