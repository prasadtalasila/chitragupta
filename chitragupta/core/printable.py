"""A file's name as it may be shown: raw, one from elsewhere could drive the terminal or forge a
line of its own.
"""


def printable(text: str) -> str:
    return "".join(
        char
        if char.isprintable()
        else char.encode("unicode_escape", "surrogatepass").decode("ascii")
        for char in text
    )
