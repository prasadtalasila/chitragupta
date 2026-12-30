"""Small pieces of text the messages, reports and prompts of every layer share."""


def one_line(text: str) -> str:
    """Every run of white space, a no-break space included, becomes one space: a newline left in
    would end the blockquote or the list item the text is put in.
    """
    return " ".join(text.split())


def ending_of(text: str) -> str:
    """The line end an edit of `text` writes."""
    return "\r\n" if "\r\n" in text else "\n"


def counted(count: int, noun: str) -> str:
    return f"{count} {noun}" if count == 1 else f"{count} {noun}s"
