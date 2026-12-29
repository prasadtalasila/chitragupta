import pytest

from chitragupta.core import config, events
from chitragupta.core.draft import style_exceptions
from chitragupta.core.review.verbatim_check import _lexical
from tests.conftest import drafted_as


@pytest.fixture
def paths(tmp_path, monkeypatch):
    exceptions = tmp_path / "style_exceptions.toml"
    acronyms = tmp_path / "acronyms.toml"
    monkeypatch.setattr(config, "STYLE_EXCEPTIONS_PATH", exceptions)
    monkeypatch.setattr(config, "OLD_STYLE_EXCEPTIONS_PATH", tmp_path / "old" / exceptions.name)
    monkeypatch.setattr(config, "ACRONYMS_PATH", acronyms)
    return exceptions, acronyms


def test_absent_file_has_no_terms(paths):
    assert style_exceptions.file_terms() == ()


def test_terms_are_read_in_order(paths):
    paths[0].write_text('terms = ["Unified Process", " Rational Rose "]\n')
    assert style_exceptions.file_terms() == ("Unified Process", "Rational Rose")


def test_missing_terms_key_is_empty(paths):
    paths[0].write_text("# nothing yet\n")
    assert style_exceptions.file_terms() == ()


@pytest.mark.parametrize(
    "body",
    ["terms = [", "trems = []", 'terms = "x"', 'terms = [""]', "terms = [1]"],
    ids=["malformed", "unknown-key", "non-list", "empty-string", "non-string"],
)
def test_bad_file_raises_naming_the_path(paths, body):
    paths[0].write_text(body)
    with pytest.raises(ValueError, match="style_exceptions.toml"):
        style_exceptions.file_terms()


def test_unreadable_file_raises(paths):
    paths[0].mkdir()
    with pytest.raises(ValueError, match="style_exceptions.toml"):
        style_exceptions.file_terms()


def test_terms_merge_the_vocabulary(paths):
    paths[1].write_text('UML = "Unified Modeling Language"\n')
    paths[0].write_text('terms = ["unified modeling language", "Rational Rose"]\n')
    found = style_exceptions.terms()
    assert [t for t in found if t.lower() == "unified modeling language"] == [
        "unified modeling language"
    ]
    assert "Rational Rose" in found
    assert "Portable Document Format" in found


def test_terms_are_longest_first(paths):
    paths[1].write_text('AB = "Alpha Beta Gamma"\n')
    paths[0].write_text('terms = ["Xy", "Longer Term"]\n')
    found = style_exceptions.terms()
    assert list(found) == sorted(found, key=len, reverse=True)
    assert found.index("Alpha Beta Gamma") < found.index("Longer Term") < found.index("Xy")


def _finding(line, start, end, check="chitragupta.DialectGB"):
    return {"Check": check, "Line": line, "Span": [start, end], "Match": "x"}


@pytest.fixture
def uml(paths):
    paths[1].write_text('UML = "Unified Modeling Language"\n')


def test_dialect_finding_inside_a_term_is_dropped(uml):
    text = "The Unified Modeling Language is used.\n"
    assert style_exceptions.drop_exempt([_finding(1, 13, 20)], text) == []


def test_same_word_outside_the_term_is_kept(uml):
    text = "Modeling is not the Unified Modeling Language.\n"
    kept = style_exceptions.drop_exempt([_finding(1, 1, 8), _finding(1, 29, 36)], text)
    assert kept == [_finding(1, 1, 8)]


def test_acronyms_rule_is_never_dropped(uml):
    finding = _finding(1, 13, 20, check="chitragupta.Acronyms")
    text = "The Unified Modeling Language is used.\n"
    assert style_exceptions.drop_exempt([finding], text) == [finding]


def test_term_at_the_start_of_a_longer_word_does_not_exempt(paths):
    paths[0].write_text('terms = ["Rose"]\n')
    text = "A Rosette is not Rose.\n"
    finding = _finding(1, 3, 6)  # "Rose" inside "Rosette": needs the trailing guard
    assert style_exceptions.drop_exempt([finding], text) == [finding]


def test_term_at_the_end_of_a_longer_word_does_not_exempt(paths):
    paths[0].write_text('terms = ["Rose"]\n')
    text = "A Prose line.\n"
    finding = _finding(1, 4, 7)  # "rose" inside "Prose": needs the leading guard
    assert style_exceptions.drop_exempt([finding], text) == [finding]


def test_regex_metacharacters_in_a_term(paths):
    paths[0].write_text('terms = ["C++ Runtime"]\n')
    text = "The C++ Runtime and a CCC Runtime.\n"
    inside, outside = _finding(1, 5, 7), _finding(1, 27, 33)
    assert style_exceptions.drop_exempt([inside, outside], text) == [outside]


def test_non_ascii_before_the_term(uml):
    text = "Café and the Unified Modeling Language.\n"
    assert style_exceptions.drop_exempt([_finding(1, 22, 29)], text) == []


def test_finding_on_a_line_past_the_text_is_kept(uml):
    finding = _finding(9, 1, 3)
    assert style_exceptions.drop_exempt([finding], "one line\n") == [finding]


OLD_READ = (
    "[note] content/style_exceptions.toml is read, but its place is now "
    "content/style/style_exceptions.toml. Move it there."
)
OLD_NOT_READ = (
    "[note] content/style_exceptions.toml is not read: content/style/style_exceptions.toml is. "
    "Merge the two, then delete the old one."
)


def _terms(path, *terms):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"terms = {list(terms)}\n", encoding="utf-8")
    return path


class TestTheMove:
    @pytest.fixture(autouse=True)
    def project(self, isolated_config, monkeypatch):
        monkeypatch.setattr(config, "PROJECT_ROOT", config.CONTENT_DIR.parent)

    @pytest.fixture
    def notes(self):
        seen = []
        with events.sink(lambda event: seen.append(event["text"])):
            yield seen

    def test_the_new_place_alone_is_read_with_no_note(self, notes):
        path = _terms(config.STYLE_DIR / "style_exceptions.toml", "Rational Rose")
        assert style_exceptions.file_terms() == ("Rational Rose",)
        assert style_exceptions.exceptions_path() == path
        assert notes == []

    def test_with_neither_the_new_place_is_named_and_no_note_is_sent(self, notes):
        assert style_exceptions.exceptions_path() == config.STYLE_EXCEPTIONS_PATH
        assert style_exceptions.file_terms() == ()
        assert notes == []

    def test_the_old_place_alone_is_read_with_one_note_over_two_calls(self, notes):
        old = _terms(config.CONTENT_DIR / "style_exceptions.toml", "Rational Rose")
        assert style_exceptions.exceptions_path() == old
        assert style_exceptions.file_terms() == ("Rational Rose",)
        assert style_exceptions.file_terms() == ("Rational Rose",)
        assert notes == [OLD_READ]

    def test_with_both_the_new_one_is_read_and_one_note_says_so(self, notes):
        _terms(config.OLD_STYLE_EXCEPTIONS_PATH, "Old Name")
        _terms(config.STYLE_EXCEPTIONS_PATH, "New Name")
        assert style_exceptions.file_terms() == ("New Name",)
        assert style_exceptions.file_terms() == ("New Name",)
        assert notes == [OLD_NOT_READ]

    def test_a_file_where_the_folder_belongs_leaves_the_old_place_read(self, notes):
        _terms(config.OLD_STYLE_EXCEPTIONS_PATH, "Rational Rose")
        config.STYLE_DIR.write_text("not a folder", encoding="utf-8")
        assert style_exceptions.file_terms() == ("Rational Rose",)
        assert notes == [OLD_READ]

    @pytest.mark.parametrize("body, found", [("", ()), ("terms = [", None)])
    def test_an_empty_or_malformed_new_file_never_falls_back(self, body, found):
        _terms(config.OLD_STYLE_EXCEPTIONS_PATH, "Old Name")
        _terms(config.STYLE_EXCEPTIONS_PATH).write_text(body, encoding="utf-8")
        if found is None:
            with pytest.raises(ValueError) as raised:
                style_exceptions.file_terms()
            assert str(raised.value).startswith(f"{config.STYLE_EXCEPTIONS_PATH}: ")
        else:
            assert style_exceptions.file_terms() == found

    def test_a_malformed_old_file_raises_naming_its_own_path(self):
        old = _terms(config.OLD_STYLE_EXCEPTIONS_PATH)
        old.write_text("terms = [", encoding="utf-8")
        with pytest.raises(ValueError) as raised:
            style_exceptions.file_terms()
        assert str(raised.value).startswith(f"{old}: malformed TOML")

    def test_a_content_directory_outside_the_project_is_named_in_full(self, notes, monkeypatch):
        monkeypatch.setattr(config, "PROJECT_ROOT", config.CONTENT_DIR / "elsewhere")
        old = _terms(config.OLD_STYLE_EXCEPTIONS_PATH, "Rational Rose")
        style_exceptions.file_terms()
        assert notes[0].startswith(f"[note] {old} is read, ")

    def test_the_verbatim_scan_reads_the_same_terms(self):
        draft = drafted_as("# One\n\nText.\n")
        _terms(config.OLD_STYLE_EXCEPTIONS_PATH, "Rational Rose")
        assert ("rational", "rose") in _lexical.scan(draft, None, 0).context.allowlist
        _terms(config.STYLE_EXCEPTIONS_PATH, "Unified Process")
        masked = _lexical.scan(draft, None, 0).context.allowlist
        assert ("unified", "process") in masked
        assert ("rational", "rose") not in masked
