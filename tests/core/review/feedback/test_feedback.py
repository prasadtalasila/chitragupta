import json
import re

import pytest

from chitragupta.core import config
from chitragupta.core.draft import authorship
from chitragupta.core.draft.dossier import FEEDBACK_JSON, _versions, dossier_dir
from chitragupta.core.draft.dossier.archive import bundle_members
from chitragupta.core.fingerprint import fingerprint
from chitragupta.core.refusals import NotFound, UsageRefused
from chitragupta.core.review import feedback
from chitragupta.core.review.feedback._rewrite_evidence import MAX_EVIDENCE
from tests.conftest import add_citable

SYNC, SURVEY = "sample_dt_sync_2023", "sample_dt_overview_2024"
FIRST = f"Threshold push matched\nthat volume by 71 percent [@{SYNC}]."
SAID = " ".join(FIRST.split())
DRAFT = f"""# Twins

Opening words.

## Keeping it true

{FIRST} It drifts slowly.

- One item, wrapped
  over two lines.

| Cell one | cell two |
|---|---|

```sh
run the first thing

run the second thing
```

$$
a = b
$$

## Other

It holds elsewhere [@{SURVEY}]. It repeats. It repeats.
"""
TEX = rf"""\section{{Keeping it true}}

It drifts slowly \citep{{{SYNC}}}.

\begin{{verbatim}}
code line here

more code here
\end{{verbatim}}

\begin{{equation}}
a = b
\end{{equation}}

\begin{{tabular}}{{ll}}
left & right
\end{{tabular}}
"""


@pytest.fixture(autouse=True)
def corpus(ledger_con):
    for key in (SYNC, SURVEY):
        add_citable(ledger_con, key, title=key)


def made(text=DRAFT, name="survey.md"):
    draft = config.DRAFTS_DIR / "dt" / name
    draft.parent.mkdir(parents=True, exist_ok=True)
    draft.write_text(text, encoding="utf-8")
    dossier_dir(draft).mkdir(parents=True, exist_ok=True)
    return draft


def handoff(draft):
    return dossier_dir(draft) / FEEDBACK_JSON


def said(quote, text="Say why.", kind="note"):
    return {"kind": kind, "quote": quote, "text": text}


def built(draft, *comments, section="Keeping it true", **more):
    raw = {"section": section, "comments": list(comments), **more}
    handoff(draft).write_text(json.dumps(raw), encoding="utf-8")
    return feedback.build_feedback(str(draft))


def rewrite(text, quote=SAID):
    return said(quote, text, "rewrite")


def left_out(*comments, text=DRAFT, name="survey.md", **more):
    found = built(made(text, name), *comments, **more)
    assert found["comments"] == []
    (sentence,) = found["dropped"]
    return sentence


def test_comments_are_placed_on_the_drafts_own_words():
    draft = made()
    found = built(draft, said(SAID), said("It drifts slowly.", "How slowly?", "question"))
    first, second = found["comments"]
    assert (first["kind"], first["quote"], first["line"]) == ("note", FIRST, 7)
    assert first["span"] == {"from_line": 7, "from_col": 0, "to_line": 8, "to_col": 49}
    assert (second["kind"], second["text"], second["warnings"]) == ("question", "How slowly?", [])
    assert (found["section"], found["section_line"]) == ("Keeping it true", 5)
    assert found["fingerprint"] == fingerprint([draft])
    assert found["dropped"] == []


def test_the_same_comment_has_the_same_id_and_is_printed_once():
    draft = made()
    one = built(draft, said(SAID), said(FIRST), said(SAID, "Another."))["comments"]
    again = built(draft, said(SAID))["comments"]
    assert len(one) == 2 and one[0]["id"] == again[0]["id"] != one[1]["id"]
    assert re.fullmatch(r"[0-9a-f]{8}", one[0]["id"])


def test_one_comment_left_out_leaves_the_others():
    found = built(made(), said("Nowhere."), said(SAID))
    assert [c["quote"] for c in found["comments"]] == [FIRST]
    assert found["dropped"] == [
        "Comment 1 of those given was left out: its quote is not in the draft as written."
    ]


@pytest.mark.parametrize(
    "quote,why",
    [
        ("It repeats.", "its quote is in the draft 2 times; quote more of the sentence."),
        ("It holds elsewhere", "its quote is outside the section."),
        ("run the second thing", "its quote is not words of one paragraph."),
        ("a = b", "its quote is not words of one paragraph."),
        ("Cell one", "its quote is not words of one paragraph."),
        ("Keeping it true", "its quote is not words of one paragraph."),
        ("It drifts slowly. - One item", "its quote is not words of one paragraph."),
    ],
)
def test_a_quote_that_is_not_one_place_in_the_sections_prose_is_left_out(quote, why):
    assert left_out(said(quote)) == f"Comment 1 of those given was left out: {why}"


def test_a_list_item_can_be_quoted():
    (one,) = built(made(), said("One item, wrapped over two lines."))["comments"]
    assert one["line"] == 10


@pytest.mark.parametrize("quote", ["more code here", "a = b", "left & right"])
def test_latex_code_equations_and_tables_cannot_be_quoted(quote):
    assert "not words of one paragraph" in left_out(said(quote), text=TEX, name="ch.tex")


@pytest.mark.parametrize(
    "words",
    [
        "See [@not_in_ledger_2020].",
        "See @not_in_ledger_2020.",
        "See `not_in_ledger_2020`.",
        "See not_in_ledger_2020.",
        r"See \citep{not_in_ledger_2020}.",
        r"See not\_in\_ledger\_2020.",
    ],
)
@pytest.mark.parametrize("kind", ["note", "question", "rewrite"])
def test_no_comment_names_a_key_the_ledger_does_not_hold(words, kind):
    assert left_out(said(SAID, words, kind)) == (
        "Comment 1 of those given was left out: it names not_in_ledger_2020, "
        "which is not a parsed paper in the ledger."
    )


def test_a_note_may_name_a_ledger_paper_the_section_does_not_cite_and_a_rewrite_may_not():
    (one,) = built(made(), said(SAID, f"[@{SURVEY}] says more."))["comments"]
    assert SURVEY in one["text"]
    assert left_out(rewrite(f"It matched 71 percent [@{SYNC}; @{SURVEY}].")) == (
        f"Comment 1 of those given was left out: its rewrite cites {SURVEY}, which the section does not cite."
    )


@pytest.mark.parametrize(
    "text,why",
    [
        (SAID, "its rewrite changes nothing."),
        (FIRST, "its rewrite changes nothing."),
        (
            "## It drifts",
            "its rewrite starts a heading, list, table or code block, or holds LaTeX structure.",
        ),
        (
            "- It drifts",
            "its rewrite starts a heading, list, table or code block, or holds LaTeX structure.",
        ),
        (
            "| It drifts",
            "its rewrite starts a heading, list, table or code block, or holds LaTeX structure.",
        ),
        (
            "```",
            "its rewrite starts a heading, list, table or code block, or holds LaTeX structure.",
        ),
    ],
)
def test_a_rewrite_that_is_not_new_prose_is_left_out(text, why):
    assert left_out(rewrite(text)) == f"Comment 1 of those given was left out: {why}"


def test_a_latex_rewrite_with_a_bare_percent_sign_is_left_out():
    quote = rf"It drifts slowly \citep{{{SYNC}}}."
    draft = made(TEX, "ch.tex")
    bad = rewrite(rf"It drifts 5% a day \citep{{{SYNC}}}.", quote)
    good = rewrite(rf"It drifts by 5\% a day \citep{{{SYNC}}}.", quote)
    found = built(draft, bad, good)
    assert [c["warnings"] for c in found["comments"]] == [["Adds the number 5"]]
    assert found["dropped"] == [
        "Comment 1 of those given was left out: its rewrite holds a % that would start a LaTeX comment."
    ]


def test_a_rewrite_is_one_line_and_warns_of_what_it_loses_and_adds():
    (one,) = built(made(), rewrite("It matched\nthat volume by 71 or 80.5 percent."))["comments"]
    assert one["text"] == "It matched that volume by 71 or 80.5 percent."
    assert one["warnings"] == [f"Drops the citation [@{SYNC}]", "Adds the number 80.5"]


def test_a_number_after_a_citation_is_read():
    text = f"By 71 percent [@{SYNC}], 80 on a bad day."
    (one,) = built(made(), rewrite(text))["comments"]
    assert one["warnings"] == ["Adds the number 80"]


def test_a_kept_paper_may_be_cited_with_ground_and_not_without():
    draft = made()
    kept = f"# Kept evidence\n\n## `{SURVEY}`\n\nclaim: twins drift\n"
    (dossier_dir(draft) / "evidence.md").write_text(kept, encoding="utf-8")
    comment = rewrite(f"It matched 71 percent [@{SYNC}; @{SURVEY}].")
    without = built(draft, comment)
    assert (without["ground"], without["comments"]) == (False, [])
    raw = {"section": "Keeping it true", "comments": [comment]}
    handoff(draft).write_text(json.dumps(raw), encoding="utf-8")
    found = feedback.build_feedback(str(draft), ground=True)
    assert (found["ground"], found["dropped"], len(found["comments"])) == (True, [], 1)


def test_ground_allows_every_kept_paper_however_long_the_evidence_is():
    draft = made()
    long = f"# Kept evidence\n\n## `{SURVEY}`\n\nclaim: {'x' * MAX_EVIDENCE}\n"
    (dossier_dir(draft) / "evidence.md").write_text(long, encoding="utf-8")
    comment = rewrite(f"It matched 71 percent [@{SYNC}; @{SURVEY}].")
    asked = feedback.asked_of({"section": "Keeping it true", "comments": [comment]})
    found = feedback.check(draft, asked, ground=True)
    assert (found.dropped, len(found.comments)) == ([], 1)


BRACES = r"""\section{One}

It \emph{drifts} slowly, by 5\%. % a { brace
It lags \emph{here. It stays} so.
"""
UNPAIRED = (
    "Comment 1 of those given was left out: its rewrite leaves a LaTeX brace without its pair."
)


@pytest.mark.parametrize(
    "quote, text, dropped",
    [
        (r"It \emph{drifts} slowly", r"It \emph{drifts", True),
        (r"It \emph{drifts} slowly", "It drifts} slowly", True),
        (r"It \emph{drifts} slowly", r"It }drifts{", True),
        (r"It \emph{drifts} slowly", r"It drifts \{", False),
        (r"It \emph{drifts} slowly", r"It drifts \\{", True),
        (r"It \emph{drifts} slowly", r"It \textbf{\emph{drifts}}", False),
        (r"It lags \emph{here.", r"It lags \emph{there.", False),
        (r"It lags \emph{here.", "It lags here.", True),
        ("slowly, by 5\\%. % a { brace\nIt lags", "slowly. It lags", False),
    ],
)
def test_a_latex_rewrites_braces_balance_as_its_quotes_do(quote, text, dropped):
    draft = made(BRACES, "ch.tex")
    found = built(draft, {"kind": "rewrite", "quote": quote, "text": text}, section="One")
    assert found["dropped"] == ([UNPAIRED] if dropped else [])


def test_a_markdown_rewrite_may_hold_a_lone_brace():
    found = built(made(), rewrite(f"It matched a {{ by 71 percent [@{SYNC}]."))
    assert found["dropped"] == []


def test_no_section_is_the_text_above_the_first():
    found = built(made(), said("Opening words."), section=None)
    assert (found["section"], found["section_line"], len(found["comments"])) == (None, 1, 1)


def test_the_handoff_is_gone_whatever_came_of_it():
    draft = made()
    built(draft, said(SAID))
    assert not handoff(draft).exists()
    with pytest.raises(UsageRefused, match="No section is titled"):
        built(draft, said(SAID), section="Nowhere")
    assert not handoff(draft).exists()
    handoff(draft).write_bytes(b"\xff{")
    with pytest.raises(UsageRefused, match="feedback.json is not JSON"):
        feedback.build_feedback(str(draft))
    assert not handoff(draft).exists()


def test_a_missing_handoff_or_draft_says_so():
    draft = made()
    with pytest.raises(NotFound, match="Write feedback.json in .*survey first"):
        feedback.build_feedback(str(draft))
    with pytest.raises(NotFound):
        feedback.build_feedback(str(draft.with_name("gone.md")))


@pytest.mark.parametrize(
    "raw,why",
    [
        ([], "one object"),
        ({"comments": []}, "at least one comment"),
        ({"comments": "x"}, "`comments` is a list"),
        ({"comments": [said(SAID)] * 21}, "at most 20 comments"),
        ({"comments": ["x"]}, "Comment 1 is not an object"),
        ({"comments": [said(SAID, kind="rant")]}, "Comment 1's `kind`"),
        ({"comments": [said("  ")]}, "Comment 1's `quote`"),
        ({"comments": [said(SAID, 7)]}, "Comment 1's `text`"),
        ({"comments": [said(SAID, "x" * 2001)]}, "Comment 1's `text`"),
        ({"section": 3, "comments": [said(SAID)]}, "`section`"),
        ({"line": "7", "comments": [said(SAID)]}, "`line`"),
        ({"line": True, "comments": [said(SAID)]}, "`line`"),
    ],
)
def test_a_handoff_of_another_shape_is_refused(raw, why):
    with pytest.raises(UsageRefused, match=re.escape(why)):
        feedback.asked_of(raw)


def test_a_handoff_too_big_to_read_or_to_print_is_refused():
    draft = made()
    handoff(draft).write_text(" " * (feedback.MAX_FILE + 1), encoding="utf-8")
    with pytest.raises(UsageRefused, match="too long"):
        feedback.build_feedback(str(draft))
    assert not handoff(draft).exists()
    with pytest.raises(UsageRefused, match="too long to print"):
        built(draft, *(said(SAID, f"{n} " + "é" * 1500) for n in range(3)))


def test_snapshots_and_exports_leave_the_handoff_out():
    draft = made()
    (dossier_dir(draft) / "scope.md").write_text("scope\n", encoding="utf-8")
    handoff(draft).write_text("{}", encoding="utf-8")
    snap = _versions.take(draft, trigger="manual", label="now", with_dossier=True)
    assert [p.name for p in (snap.path / "dossier").iterdir()] == ["scope.md"]
    names = [name for _, name in bundle_members([], False)]
    assert any(name.endswith("scope.md") for name in names)
    assert not any(name.endswith(FEEDBACK_JSON) for name in names)


def test_the_run_is_the_open_one_of_this_session_or_a_new_one(monkeypatch):
    draft = made()
    assert built(draft, said(SAID))["run"] is None
    where = ("codex", "s1")
    monkeypatch.setattr(feedback, "run_session", lambda: where)
    fresh = built(draft, said(SAID))["run"]
    assert re.fullmatch(r"r[0-9a-f]{12}", fresh["id"])
    assert (fresh["harness"], fresh["session"]) == where
    authorship.start(draft, authorship.Run(*where))
    held = built(draft, said(SAID))["run"]
    assert held == built(draft, said(SAID))["run"] != fresh


def test_a_quote_is_placed_again_after_an_edit_elsewhere_and_lost_when_it_changed():
    draft = made()
    draft.write_text("New line.\n\n" + DRAFT, encoding="utf-8")
    found = feedback.place(draft, {"a": FIRST, "b": "Threshold pull", "c": "It repeats."})
    assert found["fingerprint"] == fingerprint([draft])
    (one,) = found["places"]
    assert (one["id"], one["line"], one["quote"]) == ("a", 9, FIRST)
    assert one["span"]["from_line"] == 9


@pytest.mark.parametrize("name,text", [("survey.md", DRAFT), ("ch.tex", TEX)])
def test_a_draft_with_windows_line_ends_is_quoted_as_the_editor_shows_it(name, text):
    draft = made("", name)
    draft.write_bytes(text.replace("\n", "\r\n").encode("utf-8"))
    quote = SAID if name == "survey.md" else "It drifts slowly"
    (one,) = built(draft, said(quote))["comments"]
    assert "\r" not in one["quote"]
    assert one["line"] == (7 if name == "survey.md" else 3)
    (here,) = feedback.place(draft, {"a": one["quote"]})["places"]
    assert (here["quote"], here["span"]) == (one["quote"], one["span"])
    assert feedback.place(draft, {})["fingerprint"] == fingerprint([draft])


def test_a_draft_that_is_not_text_is_refused_before_the_handoff_is_read():
    draft = made()
    draft.write_bytes(b"\xff\xfe")
    handoff(draft).write_text("{}", encoding="utf-8")
    with pytest.raises(UsageRefused, match="not UTF-8"):
        feedback.build_feedback(str(draft))
    assert handoff(draft).exists()
    with pytest.raises(UsageRefused, match="not UTF-8"):
        feedback.place(draft, {"a": "x"})


@pytest.mark.parametrize(
    "text,quote",
    [
        ("---\ntitle: A twin\n---\n\nWords.\n", "title: A twin"),
        ("<!-- hidden words here -->\n\nWords.\n", "hidden words here"),
        ("A title in words\n================\n\nWords.\n", "A title in words"),
    ],
    ids=["front-matter", "comment", "setext"],
)
def test_words_no_reader_reads_as_prose_cannot_be_quoted(text, quote):
    assert "not words of one paragraph" in left_out(said(quote), text=text, section=None)


def test_a_latex_comment_cannot_be_quoted():
    text = "Words.\n\n% hidden words here\n"
    found = left_out(said("hidden words here"), text=text, name="ch.tex", section=None)
    assert "not words of one paragraph" in found


@pytest.mark.parametrize(
    "text",
    [
        "---",
        "=== a",
        "*** a",
        "$$ a",
        ": a",
        "<div>a",
        "[^1]: a",
        "a \\input{b}",
        "a \\end{document}",
    ],
)
def test_a_rewrite_that_would_change_the_drafts_structure_is_left_out(text):
    assert "starts a heading, list, table or code block, or holds LaTeX structure" in left_out(
        rewrite(text)
    )
