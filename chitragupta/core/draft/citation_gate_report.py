"""The citation gate's PASS/FAIL lines for one file, in one formatter.

So `draft gate`, `render`'s pre-gate and `unit accept` report in the same
words (#1118). Standard library only.
"""

from collections.abc import Mapping


def format_file(checked: Mapping) -> str:
    """One `citation_gate.GateFile` in the gate's own shape, each line ending
    in a newline.

    An unresolved key either has no ledger row (as good as fabricated) or
    is a real `.bib` entry whose PDF never parsed (#1118); the line names
    the status, so the fix is on it.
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
        else:
            lines.append(
                f"        {label}:{key['line']}: @{key['citekey']} is in the ledger but has no "
                f"parsed PDF (status {key['status']}) -- attach its PDF in Zotero and run sync "
                "again"
            )
    return "\n".join(lines) + "\n"
