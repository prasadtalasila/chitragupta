"""The citation gate's PASS/FAIL lines for one file, so `draft gate`, `render`'s pre-gate and `unit
accept` report in the same words.
"""

from collections.abc import Mapping

from chitragupta.core.ledger_citable import STALE


def format_file(checked: Mapping) -> str:
    """An unresolved key has no ledger row (as good as fabricated), is a real `.bib` entry whose
    PDF never parsed, or left the bib at the last sync; the line says which.
    """
    label = checked["path"]
    if checked["outside"] is not None:
        return f"FAIL  {label}: {checked['outside']}\n"
    if checked["ok"]:
        return (
            f"OK    {label}: {checked['citations']} citation(s), all verified against the ledger.\n"
        )
    lines = [f"FAIL  {label}: {len(checked['unknown'])} unresolved citekey(s):"]
    for key in checked["unknown"]:
        if key["status"] is None:
            why = "not found in ledger -- not sourced from bib sync"
            lines.append(f"        {label}:{key['line']}: @{key['citekey']} {why}")
        elif key["status"] == STALE:
            lines.append(
                f"        {label}:{key['line']}: @{key['citekey']} is no longer in the bib file: "
                "the last sync found it gone. Its ledger row is kept, so nothing is lost -- if "
                "the export was cut short, export again and run sync; if the paper has a new "
                "key, run `chitragupta draft dossier apply-renames` on this draft"
            )
        else:
            lines.append(
                f"        {label}:{key['line']}: @{key['citekey']} is in the ledger but has no "
                f"parsed PDF (status {key['status']}) -- attach its PDF in Zotero and run sync "
                "again"
            )
    return "\n".join(lines) + "\n"
