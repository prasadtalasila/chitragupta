import typing

import pytest

from chitragupta.core.policy import cards

SIGN = "python -m chitragupta.draft spec sign"
ACCEPT = "python -m chitragupta.draft unit accept"


@pytest.mark.parametrize(
    "line, subject",
    [
        (f"{SIGN} dt --by Ann", cards.SignOff("draft spec sign", "dt", None, "Ann")),
        (f"{SIGN} dt --b Ann", cards.SignOff("draft spec sign", "dt", None, "Ann")),
        (f"{SIGN} dt --by=Ann", cards.SignOff("draft spec sign", "dt", None, "Ann")),
        (f"{SIGN} --b=Ann dt", cards.SignOff("draft spec sign", "dt", None, "Ann")),
        (f"{SIGN} dt --by 'Ann Lee'", cards.SignOff("draft spec sign", "dt", None, "Ann Lee")),
        (f"{SIGN} dt", cards.SignOff("draft spec sign", "dt", None, "")),
        (f"{SIGN} dt --json", cards.SignOff("draft spec sign", "dt", None, "")),
        (f"{ACCEPT} dt intro", cards.SignOff("draft unit accept", "dt", "intro", None)),
        (
            "python -P -m chitragupta.draft spec sign dt --by Ann",
            cards.SignOff("draft spec sign", "dt", None, "Ann"),
        ),
        (
            f"{ACCEPT} dt intro --source a.md --sou=b.md",
            cards.SignOff("draft unit accept", "dt", "intro", None),
        ),
    ],
)
def test_sign_off_subject_reads_the_positionals_and_the_one_option(line, subject):
    assert cards.sign_off_subject(line) == subject


@pytest.mark.parametrize(
    "line",
    [
        f"{SIGN}",
        f"{SIGN} dt extra",
        f"{SIGN} dt --by",
        f"{SIGN} dt --by Ann --by Bob",
        f"{SIGN} dt --unknown x",
        f"{SIGN} dt --json=x",
        f"{SIGN} dt --",
        f"{SIGN} dt --by Ann && ls",
        f"{ACCEPT} dt",
        f"{ACCEPT} dt intro --by Ann",
        f"{ACCEPT} dt intro --source",
        "python -m chitragupta.draft spec show dt",
        "ls",
    ],
)
def test_words_it_cannot_read_give_no_subject(line):
    assert cards.sign_off_subject(line) is None


def test_the_spec_sign_card_names_the_outline_the_digest_and_the_signer():
    subject = cards.SignOff("draft spec sign", "dt", None, "Ann")
    assert cards.sign_off_card(subject, "ab12") == (
        "This records that YOU approved outline `dt` at digest `ab12`, signed as `Ann`. "
        "Approve only if you have read it."
    )


def test_the_spec_sign_card_says_when_no_name_is_given():
    subject = cards.SignOff("draft spec sign", "dt", None, "")
    assert "signed with no name" in cards.sign_off_card(subject, "ab12")


def test_the_unit_accept_card_names_the_unit_the_book_and_the_digest():
    subject = cards.SignOff("draft unit accept", "dt", "intro", None)
    assert cards.sign_off_card(subject, "ab12") == (
        "This records that YOU accepted unit `intro` of `dt` at digest `ab12`. "
        "Approve only if you have read it."
    )


def test_a_sign_off_it_cannot_read_gets_a_card_that_says_so():
    assert "could not be read" in cards.sign_off_card(None, "ab12")


def test_every_reason_has_its_text():
    reasons = set(typing.get_args(cards.Reason))
    assert set(cards.WHY) | set(cards.MESSAGES) | cards.ALLOWED == reasons
    assert not set(cards.WHY) & set(cards.MESSAGES)
    assert all(cards.WHY.values()) and all(cards.MESSAGES.values())


def test_an_ask_with_no_grant_offers_once_or_deny():
    assert cards.answers(()) == ("once", "deny")


@pytest.mark.parametrize("grants", [(("line", "ls"),), (("write", "a"), ("write", "b"))])
def test_an_ask_with_a_grant_also_offers_the_conversation(grants):
    assert cards.answers(grants) == ("once", "conversation", "deny")


def test_the_card_of_several_calls_says_why_then_lists_each_with_its_verdict():
    card = cards.several("Why.", [("a.md", "allow"), ("b.md", "ask")])
    assert card == "Why.\n\n- `a.md`: allowed\n- `b.md`: asks"


def test_an_ask_that_names_a_draft_also_offers_it():
    assert cards.answers((), "content/drafts/a.md") == ("once", "draft", "deny")
    assert cards.answers((("write", "/p"),), "content/drafts/a.md") == (
        "once",
        "draft",
        "conversation",
        "deny",
    )


def test_why_fills_in_the_draft_to_bind_and_the_bound_one():
    assert cards.why("first_write", "content/drafts/b.md") == (
        "First write to `content/drafts/b.md`. *For this draft* lets the agent write it, "
        "its dossier and its figures without asking, until you choose Take back in the "
        "draft's toolbar or start a new conversation."
    )
    assert cards.why("other_draft", "content/drafts/b.md", "content/drafts/a.md") == (
        "Outside the bound draft, `content/drafts/a.md`. *For this draft* moves the "
        "conversation to `content/drafts/b.md`, and `content/drafts/a.md` becomes read only."
    )
    assert cards.why("unlisted") == cards.WHY["unlisted"]
