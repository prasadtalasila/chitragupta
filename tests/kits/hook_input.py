import io


def typed(text):
    return io.TextIOWrapper(io.BytesIO(text.encode("utf-8")), encoding="cp1252")
