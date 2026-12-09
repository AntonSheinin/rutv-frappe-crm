from pathlib import Path


path = Path("apps/crm/crm/api/digest.py")
source = path.read_text(encoding="utf-8")


def replace_once(old, new):
    global source
    if source.count(old) != 1:
        raise ValueError(f"Unexpected digest source in {path}: {old}")
    source = source.replace(old, new, 1)


replace_once(
    'class FollowUpsSection(Section, RecentFollowUpsDue):\n',
    '''class FollowUpsSection(Section, RecentFollowUpsDue):
	def rows(self):
		rows = super().rows()
		# The widget only sets a reference title when the recipient can read the Deal.
		fallbacks = {
			row.reference_docname for row in rows
			if row.reference_doctype == "CRM Deal" and row.reference_title == row.reference_docname
		}
		if fallbacks:
			titles = {
				deal.name: deal.lead_name for deal in frappe.get_list(
					"CRM Deal", filters={"name": ["in", sorted(fallbacks)]},
					fields=["name", "lead_name"], user=self.scope.user,
				)
			}
			for row in rows:
				if row.reference_doctype == "CRM Deal" and row.reference_docname in fallbacks:
					row.reference_title = titles.get(row.reference_docname)
		return rows

''',
)
replace_once(
    '		return {\n			"title": row["title"] or row["name"],\n'
    '			"detail": joined(row["subtitle"], channel, received),',
    '		title, subtitle = record_labels(row)\n'
    '		return {\n			"title": title,\n			"detail": joined(subtitle, channel, received),',
)
replace_once(
    '		return {\n			"title": row["title"] or row["name"],\n'
    '			"detail": joined(row["subtitle"], row["status"]),',
    '		title, subtitle = record_labels(row)\n'
    '		return {\n			"title": title,\n			"detail": joined(subtitle, row["status"]),',
)
replace_once(
    'def joined(*parts) -> str:',
    '''def record_labels(row) -> tuple:
	if row["doctype"] == "CRM Deal":
		name, organization = row["subtitle"], row["title"]
		return (name, organization) if name else (organization or _("Deal"), None)
	return row["title"] or row["name"], row["subtitle"]


def joined(*parts) -> str:''',
)
path.write_text(source, encoding="utf-8")
