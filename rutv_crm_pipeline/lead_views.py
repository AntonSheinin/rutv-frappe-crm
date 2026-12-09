PHONE = "phone"


def add_lead_phone_column(columns, rows):
    if not any(column.get("key") == PHONE for column in columns):
        index = next((index + 1 for index, column in enumerate(columns) if column.get("key") == "mobile_no"), len(columns))
        columns.insert(index, {"key": PHONE, "label": "Phone", "type": "Data", "width": "10rem"})
    if PHONE not in rows:
        rows.append(PHONE)


class LeadListDefaults:
    @classmethod
    def default_list_data(cls):
        result = super().default_list_data()
        add_lead_phone_column(result["columns"], result["rows"])
        return result
