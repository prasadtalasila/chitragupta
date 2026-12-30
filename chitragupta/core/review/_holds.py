"""Whether a parsed value is an object holding the named fields, each of the kind given."""


def holds(data: object, fields: dict) -> bool:
    return isinstance(data, dict) and all(
        name in data and isinstance(data[name], kind) for name, kind in fields.items()
    )
