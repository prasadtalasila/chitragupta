from chitragupta.cli.draft import style
from chitragupta.core.draft.style import actions as style_actions
from tests.conftest import write_preferences
from tests.core.draft.silenced_kit import (  # noqa: F401
    JUST,
    VERY,
    draft,
    found_by_vale,
    occurrence,
    silenced,
)

NOT_SHOWN = "not shown: your preferences."


def text_report(draft, capsys, *flags):
    assert style.main([str(draft), "--language", "en-GB", *flags]) == 0
    return capsys.readouterr().out.splitlines()


class TestTheReport:
    def test_it_ends_with_how_many(self, draft, capsys):
        silenced((VERY, "very"))
        lines = text_report(draft, capsys)
        assert lines[-2].startswith("  2 finding(s).")
        assert lines[-1] == "  2 findings not shown: your preferences."

    def test_one_is_singular(self, draft, capsys):
        silenced((JUST, "just"))
        assert text_report(draft, capsys)[-1] == "  1 finding not shown: your preferences."

    def test_it_follows_no_findings(self, draft, found_by_vale, capsys):
        del found_by_vale[2:]
        silenced((VERY, "very"))
        assert text_report(draft, capsys)[-2:] == [
            "  no findings.",
            "  2 findings not shown: your preferences.",
        ]

    def test_nothing_is_said_when_nothing_was_left_out(self, draft, capsys):
        assert NOT_SHOWN not in "\n".join(text_report(draft, capsys))

    def test_the_dismissed_view_does_not_say_it(self, draft, capsys):
        silenced((VERY, "very"))
        assert NOT_SHOWN not in "\n".join(text_report(draft, capsys, "--dismissed"))

    def test_it_is_listed_as_dismissed_and_not_reported(self, draft, capsys):
        ident = occurrence(draft, "very")
        style_actions.build_style_dismiss(str(draft), ident)
        silenced((VERY, "very"))
        listed = text_report(draft, capsys, "--dismissed")
        assert any(line.startswith(f"           line 3  {ident}  dismissed ") for line in listed)
        assert listed[-1].startswith("  1 dismissed.")
        live = text_report(draft, capsys)
        assert ident not in "\n".join(live)
        assert live[-2].startswith("  2 finding(s).")
        assert live[-1] == "  1 finding not shown: your preferences."


class TestADamagedFile:
    def test_draft_style_exits_two_and_says_why(self, draft, capsys):
        write_preferences("{")
        assert style.main([str(draft)]) == 2
        assert "preferences.json is damaged" in capsys.readouterr().err
