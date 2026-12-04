"""Five style features measured from heading and paragraph blocks, the
same way for an example paper and for a draft (#1181).

A paper's blocks come from its passage sidecar, a draft's from its text.
Vale, with the `profile.*` rules, counts "we", passive voice and heading
case; everything else is plain Python. A heading on which both case
rules fire counts as neither and never votes.
"""

import json
import re

# The one patch point for this module's launches, as in `style_check`.
from subprocess import run as _run
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from chitragupta.core import config, ledger_paths, programs, sentences
from chitragupta.core.draft import (
    _reference_cut,
    citation_gate,
    passages,
    style_latex,
    style_profile_scan,
)
from chitragupta.core.draft.style_language import PROFILE_FILTER
from chitragupta.core.refusals import ToolMissing

FEATURES = (
    "avg-sentence-words",
    "passive-share",
    "longest-sentence-words",
    "we-per-paragraph-max",
    "heading-case",
)
REPAIR = {
    "avg-sentence-words": "guidance",
    "passive-share": "guidance",
    "longest-sentence-words": "guidance",
    "we-per-paragraph-max": "review",
    "heading-case": "edit",
}

_WORD = re.compile(r"\b\w+\b")
_REFERENCES = re.compile(
    r"^(?:[\d.]+\s+)?(?:References|Further reading|Bibliography|Works cited)\b"
)


class ProfileValeMissing(ToolMissing, RuntimeError):
    """Vale is absent or failed, so no profile measure could be made."""


@dataclass(frozen=True)
class Block:
    kind: Literal["heading", "paragraph"]
    text: str
    line: int


@dataclass(frozen=True)
class Measures:
    avg_sentence_words: float | None
    passive_share: float | None
    longest_sentence_words: int | None
    we_per_paragraph_max: int | None
    heading_case: Literal["sentence", "title"] | None
    we_by_block: dict[int, int]
    case_by_block: dict[int, str]


def paper_blocks(con, citekey: str) -> list[Block]:
    """The headings and paragraphs of a parsed paper, references cut.

    With no structural sidecar the parsed text is split on blank lines
    and every piece is a paragraph.
    """
    row = con.execute(
        "SELECT status, parsed_path FROM items WHERE citekey = ?", (citekey,)
    ).fetchone()
    if row is None or row[0] != "parsed":
        return []
    found = passages.structural_passages(citekey)
    if found:
        cut = _reference_cut.reference_cut_index(found)
        kept = found if cut is None else found[:cut]
        return [
            Block("heading" if p.label == "section_header" else "paragraph", p.text or "", i + 1)
            for i, p in enumerate(q for q in kept if q.label in ("section_header", "text"))
        ]
    parsed = ledger_paths.parsed_file(row[1])
    if parsed is None or not parsed.is_file():
        return []
    pieces = re.split(r"\n\s*\n", parsed.read_text(encoding="utf-8", errors="replace"))
    return [
        Block("paragraph", p.strip(), i + 1) for i, p in enumerate(q for q in pieces if q.strip())
    ]


def _scan(entries: list[tuple[str | None, str]]) -> list[Block]:
    """Blocks from `(heading title, body line)` pairs, one per source line.

    The references heading ends the text, and a block quote is dropped to
    its blank line: what `vale.ini`'s `BlockIgnores` skips.
    """
    blocks: list[Block] = []
    pending: list[str] = []
    start = 0

    def flush() -> None:
        if pending and not pending[0].startswith(">"):
            blocks.append(Block("paragraph", "\n".join(pending), start))
        pending.clear()

    for number, (title, body) in enumerate(entries, 1):
        if title is not None:
            flush()
            if _REFERENCES.match(title):
                return blocks
            blocks.append(Block("heading", title, number))
        elif body.strip():
            if not pending:
                start = number
            pending.append(body.strip())
        else:
            flush()
    flush()
    return blocks


def draft_blocks(draft: Path) -> list[Block]:
    """The headings and paragraphs of a `.md` or `.tex` draft, each at its
    own line. A heading is what a repair edits unattended, so a commented
    `\\section`, a `#` with no space and anything in a code fence are
    never one."""
    text = Path(draft).read_text(encoding="utf-8")
    lines = text.splitlines()
    if not citation_gate.is_latex(draft):
        return _scan(style_profile_scan.markdown_entries(lines))
    entries: list[tuple[str | None, str]] = []
    for original, plain in zip(lines, style_latex.for_vale(text).splitlines()):
        title = style_profile_scan.tex_title(original)
        if title is not None:
            entries.append((title, ""))
        else:
            entries.append((None, "" if original.lstrip().startswith("%") else plain))
    return _scan(entries)


def run_profile_vale(blocks: list[Block]) -> list[dict]:
    """Vale's `profile.*` findings for `blocks`, each with a `"block"`
    index. Blocks are flattened to one line each, so block `i` sits on
    line `2 * i + 1`. Always the shipped `vale.ini`: a house `vale_config`
    would make a measured table differ by machine."""
    vale = programs.resolve_program("vale")
    if vale is None:
        raise ProfileValeMissing(
            "vale is not on PATH, so no style profile was measured. See assets/vale/README.md."
        )
    joined = "\n\n".join(
        ("# " if b.kind == "heading" else "") + " ".join(b.text.split()) for b in blocks
    )
    result = _run(
        [
            vale,
            f"--config={config.SHIPPED_VALE_CONFIG_PATH}",
            "--output=JSON",
            "--no-exit",
            f"--filter={PROFILE_FILTER}",
            "--ext=.md",
        ],
        input=joined,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        cwd=config.PROJECT_ROOT,
    )
    if result.returncode != 0 and not result.stdout.strip():
        raise ProfileValeMissing(
            f"vale exited {result.returncode} "
            f"({result.stderr.strip() or 'no stderr output'}), so no style profile was measured."
        )
    try:
        payload = json.loads(result.stdout or "{}")
    except json.JSONDecodeError as exc:
        raise ProfileValeMissing(
            f"vale produced output this command could not read ({exc}). "
            f"Check {config.SHIPPED_VALE_CONFIG_PATH}."
        ) from exc
    return [
        {**finding, "block": (finding["Line"] - 1) // 2}
        for findings in payload.values()
        for finding in findings
    ]


def _heading_case(fired: set[str]) -> str:
    if fired == {"profile.SentenceCase", "profile.TitleCase"}:
        return "neither"
    if "profile.TitleCase" in fired:
        return "sentence"
    if "profile.SentenceCase" in fired:
        return "title"
    return "both"


def _majority(case_by_block: dict[int, str]) -> Literal["sentence", "title"] | None:
    votes = list(case_by_block.values())
    sentence, title = votes.count("sentence"), votes.count("title")
    if sentence > title:
        return "sentence"
    if title > sentence:
        return "title"
    return None


def measure(blocks: list[Block]) -> Measures:
    """The five features of `blocks`; every number is None with no
    paragraph."""
    paragraphs = [i for i, b in enumerate(blocks) if b.kind == "paragraph"]
    sentence_words = [
        len(_WORD.findall(s))
        for i in paragraphs
        for s in sentences.split(blocks[i].text)
        if _WORD.search(s)
    ]
    if not sentence_words:
        return Measures(None, None, None, None, None, {}, {})
    findings = run_profile_vale(blocks)
    we_by_block = {i: 0 for i in paragraphs}
    passive = 0
    fired: dict[int, set[str]] = {}
    for finding in findings:
        check, index = finding["Check"], finding["block"]
        if check == "profile.We" and index in we_by_block:
            we_by_block[index] += 1
        elif check == "profile.Passive" and index in we_by_block:
            passive += 1
        elif check in ("profile.SentenceCase", "profile.TitleCase"):
            fired.setdefault(index, set()).add(check)
    case_by_block = {
        i: _heading_case(fired.get(i, set()))
        for i, b in enumerate(blocks)
        if b.kind == "heading" and len(_WORD.findall(b.text)) > 1
    }
    return Measures(
        avg_sentence_words=round(sum(sentence_words) / len(sentence_words), 1),
        passive_share=round(passive / len(sentence_words), 2),
        longest_sentence_words=max(sentence_words),
        we_per_paragraph_max=max(we_by_block.values()),
        heading_case=_majority(case_by_block),
        we_by_block=we_by_block,
        case_by_block=case_by_block,
    )


def value(measures: Measures, feature: str) -> float | int | str | None:
    """The measured `feature` (a name from `FEATURES`)."""
    if feature not in FEATURES:
        raise ValueError(f"unknown style feature: {feature}")
    return getattr(measures, feature.replace("-", "_"))
