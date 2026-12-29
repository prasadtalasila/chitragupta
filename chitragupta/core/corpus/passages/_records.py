"""What both parsers write into a passage sidecar: one record per unit.

Stdlib-only: the Docling document is duck-typed, not imported.
"""

# Running heads, page numbers and captions are left out, or a claim could "match" a journal name
# repeated on every page. An undecoded formula has no text and is dropped.
PASSAGE_LABELS = frozenset({"text", "list_item", "section_header", "title", "formula"})


def passage_records(dl_doc) -> list[dict]:
    records = []
    for item in getattr(dl_doc, "texts", []):
        label = str(getattr(item, "label", "")).rsplit(".", maxsplit=1)[-1].lower()
        text = (getattr(item, "text", "") or "").strip()
        if label not in PASSAGE_LABELS or not text:
            continue
        records.append(_record(item, text, label))
    # An export that raises propagates: a swallowed one would write a sidecar missing these units.
    for table in getattr(dl_doc, "tables", []):
        text = (table.export_to_markdown(dl_doc) or "").strip()
        caption = (
            (table.caption_text(dl_doc) or "").strip() if hasattr(table, "caption_text") else ""
        )
        # A draft cites the table by its caption; the export may already open with it.
        if caption and not text.startswith(caption):
            text = f"{caption}\n{text}"
        if text:
            records.append(_record(table, text, "table"))
    return records


def _record(item, text: str, label: str) -> dict:
    prov = item.prov[0] if getattr(item, "prov", None) else None
    record = {
        "text": text,
        "label": label,
        "page": getattr(prov, "page_no", None) if prov else None,
    }
    bbox = getattr(prov, "bbox", None) if prov else None
    if bbox is not None:
        record["bbox"] = [getattr(bbox, side, None) for side in ("l", "t", "r", "b")]
    return record
