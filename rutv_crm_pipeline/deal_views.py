DEAL_NAME_FIELD = "lead_name"


def add_deal_name_column(columns, rows):
    column = next((column for column in columns if column["key"] == DEAL_NAME_FIELD), None)
    if column:
        columns.remove(column)
    else:
        column = {"key": DEAL_NAME_FIELD, "type": "Data", "width": "18rem"}
    column["label"] = "Deal Name"
    columns.insert(0, column)
    if DEAL_NAME_FIELD not in rows:
        rows.append(DEAL_NAME_FIELD)


class DealListDefaults:
    @classmethod
    def default_list_data(cls):
        result = super().default_list_data()
        add_deal_name_column(result["columns"], result["rows"])
        return result
