import unicodedata

import pytest

from chitragupta.core import citekey_safety
from chitragupta.core.corpus import bib_escapes, bib_integrity, bib_parse, bib_reader, ledger
from tests.conftest import add_item, reported


def write_bib(path, body):
    path.write_text(body, encoding="utf-8")


class TestParseAuthors:
    def test_last_comma_first(self):
        assert bib_reader._parse_authors("Smith, Jane") == [("Jane", "Smith")]

    def test_first_last_no_comma(self):
        assert bib_reader._parse_authors("Jane Smith") == [("Jane", "Smith")]

    def test_single_name_no_space(self):
        assert bib_reader._parse_authors("Cher") == [("", "Cher")]

    def test_multiple_authors(self):
        result = bib_reader._parse_authors("Smith, Jane and Doe, John")
        assert result == [("Jane", "Smith"), ("John", "Doe")]

    def test_empty_field(self):
        assert bib_reader._parse_authors("") == []

    def test_stray_whitespace_and_empty_segments(self):
        assert bib_reader._parse_authors("Smith, Jane and  and Doe, John") == [
            ("Jane", "Smith"),
            ("John", "Doe"),
        ]

    def test_separator_split_across_a_wrapped_line(self):
        assert bib_reader._parse_authors("Smith, Jane\n  and Doe, John") == [
            ("Jane", "Smith"),
            ("John", "Doe"),
        ]


class TestCleanTitle:
    def test_strips_braces(self):
        assert (
            bib_reader._clean_title("{Digital} Twins in {P4} Medicine")
            == "Digital Twins in P4 Medicine"
        )

    def test_no_braces_unchanged(self):
        assert bib_reader._clean_title("Plain Title") == "Plain Title"


class TestResolvePdfPath:
    def test_single_pdf_attachment_relative(self, tmp_path):
        pdf = tmp_path / "paper.pdf"
        pdf.write_bytes(b"%PDF-1.4")
        field = "paper.pdf:paper.pdf:application/pdf"
        assert bib_reader._resolve_pdf_path(field, tmp_path) == (str(pdf), bib_reader.PDF_RESOLVED)

    def test_absolute_path_inside_the_bib_directory(self, tmp_path):
        pdf = tmp_path / "files" / "paper.pdf"
        pdf.parent.mkdir()
        pdf.write_bytes(b"%PDF-1.4")
        field = f"paper.pdf:{pdf}:application/pdf"
        assert bib_reader._resolve_pdf_path(field, tmp_path) == (
            str(pdf),
            bib_reader.PDF_RESOLVED,
        )

    def test_nonexistent_pdf_reports_pdf_path_gone(self, tmp_path):
        field = "paper.pdf:missing.pdf:application/pdf"
        assert bib_reader._resolve_pdf_path(field, tmp_path) == (None, bib_reader.PDF_PATH_GONE)

    def test_path_pointing_at_a_directory_reports_pdf_path_gone(self, tmp_path):
        a_dir = tmp_path / "not_a_file.pdf"
        a_dir.mkdir()
        field = "paper.pdf:not_a_file.pdf:application/pdf"
        assert bib_reader._resolve_pdf_path(field, tmp_path) == (None, bib_reader.PDF_PATH_GONE)

    def test_non_pdf_mime_reports_non_pdf_attachment(self, tmp_path):
        html = tmp_path / "page.html"
        html.write_text("<html></html>")
        field = "page.html:page.html:text/html"
        assert bib_reader._resolve_pdf_path(field, tmp_path) == (
            None,
            bib_reader.PDF_NON_PDF_ATTACHMENT,
        )

    def test_non_html_non_pdf_mime_also_reports_non_pdf_attachment(self, tmp_path):
        note = tmp_path / "notes.txt"
        note.write_text("some notes")
        field = "notes.txt:notes.txt:text/plain"
        assert bib_reader._resolve_pdf_path(field, tmp_path) == (
            None,
            bib_reader.PDF_NON_PDF_ATTACHMENT,
        )

    def test_multiple_attachments_picks_the_pdf(self, tmp_path):
        pdf = tmp_path / "paper.pdf"
        pdf.write_bytes(b"%PDF-1.4")
        html = tmp_path / "page.html"
        html.write_text("<html></html>")
        field = "page.html:page.html:text/html;paper.pdf:paper.pdf:application/pdf"
        assert bib_reader._resolve_pdf_path(field, tmp_path) == (str(pdf), bib_reader.PDF_RESOLVED)

    def test_malformed_field_too_few_parts_reports_malformed(self, tmp_path):
        assert bib_reader._resolve_pdf_path("just-a-filename.pdf", tmp_path) == (
            None,
            bib_reader.PDF_MALFORMED_FILE_FIELD,
        )

    def test_pdf_mime_but_missing_file_wins_over_non_pdf_attachment(self, tmp_path):
        html = tmp_path / "page.html"
        html.write_text("<html></html>")
        field = "page.html:page.html:text/html;paper.pdf:missing.pdf:application/pdf"
        assert bib_reader._resolve_pdf_path(field, tmp_path) == (None, bib_reader.PDF_PATH_GONE)

    def test_path_containing_colons_is_reassembled(self, tmp_path):
        (attachment,) = bib_escapes.attachments("desc:a:b.pdf:application/pdf")
        assert bib_reader._attachment_pdf(attachment, tmp_path) == (
            True,
            tmp_path / "a:b.pdf",
        )


class TestCountRawEntries:
    def test_counts_each_entry_block(self):
        text = """
@article{one_2024,
  title = {One},
}

@misc{two_2024,
  title = {Two},
}
"""
        assert bib_integrity.count_raw_entries(text) == 2

    def test_excludes_comment_string_and_preamble_blocks(self):
        text = """
@comment{just a note, not an entry}

@string{someabbrev = {Some Journal}}

@preamble{"some latex preamble"}

@article{real_entry_2024,
  title = {Real Entry},
}
"""
        assert bib_integrity.count_raw_entries(text) == 1

    def test_entry_type_matching_is_case_insensitive(self):
        text = "@ARTICLE{shouty_2024,\n  title = {Shouty},\n}\n"
        assert bib_integrity.count_raw_entries(text) == 1

    def test_counts_paren_delimited_entries_too(self):
        text = "@article(paren_2024,\n  title = {Paren Form},\n)\n"
        assert bib_integrity.count_raw_entries(text) == 1

    def test_empty_text_counts_zero(self):
        assert bib_integrity.count_raw_entries("") == 0

    def test_counts_only_the_types_the_parser_keeps_when_told_them(self):
        text = (
            "@software{tool_2024,\n  title = {A Tool},\n}\n"
            "@Online(site_2024,\n  title = {A Site},\n)\n"
            "@ARTICLE{real_2024,\n  title = {Real},\n}\n"
        )
        assert bib_integrity.count_raw_entries(text) == 3
        assert bib_integrity.count_raw_entries(text, kept_types={"article"}) == 1


class TestContentlessStubsAreNotCounted:
    def test_a_contentless_misc_stub_is_not_counted(self):
        assert bib_integrity.count_raw_entries("@misc{stub_2024,\n}\n") == 0

    def test_a_stub_with_no_comma_at_all_is_not_counted(self):
        assert bib_integrity.count_raw_entries("@misc{stub_2024}\n") == 0

    def test_a_stub_in_the_paren_form_is_not_counted(self):
        assert bib_integrity.count_raw_entries("@misc(stub_2024,\n)\n") == 0

    def test_one_field_is_enough_to_count(self):
        assert bib_integrity.count_raw_entries("@misc{thin_2024,\n  title = {T},\n}\n") == 1

    def test_a_real_entry_whose_last_field_ends_in_a_brace_still_counts(self):
        assert bib_integrity.count_raw_entries("@article{k_2024,\n  title = {T}\n}\n") == 1

    def test_a_stub_does_not_hide_an_unbalanced_entry_after_it(self):
        text = (
            "@misc{stub_2024,\n}\n\n"
            "@article{bad_2024,\n  title = {Unclosed,\n  author = {A, One},\n\n"
            "@article{good_2024,\n  title = {Good},\n}\n"
        )
        assert bib_integrity.count_raw_entries(text) == 2

    def test_a_stub_does_not_hide_an_unbalanced_entry_before_it(self):
        text = (
            "@article{bad_2024,\n  title = {Unclosed,\n  author = {A, One},\n\n"
            "@misc{stub_2024,\n}\n\n"
            "@article{good_2024,\n  title = {Good},\n}\n"
        )
        assert bib_integrity.count_raw_entries(text) == 2


class TestTheDroppedEntryWarningAndTheStub:
    _STUB = "@misc{stub_2024,\n}\n"
    _GOOD = "@article{good_2024,\n  title = {Good},\n  author = {A, One},\n  year = {2024},\n}\n"
    _BAD = "@article{bad_2024,\n  title = {Unclosed,\n  author = {B, Two},\n  year = {2024},\n"

    def test_a_contentless_stub_alone_raises_no_warning(self, isolated_config, emitted):
        write_bib(isolated_config.BIB_FILE_PATH, self._GOOD + "\n" + self._STUB)
        refs = bib_reader.read_library().references
        out = reported(emitted)
        assert [r.citekey for r in refs] == ["good_2024"]
        assert "WARNING" not in out

    def test_an_unbalanced_entry_still_warns(self, isolated_config, emitted):
        write_bib(isolated_config.BIB_FILE_PATH, self._BAD + "\n" + self._GOOD)
        bib_reader.read_library()
        out = reported(emitted)
        assert "WARNING" in out
        assert "silently dropped" in out

    def test_the_stub_does_not_inflate_the_warning_it_appears_beside(
        self, isolated_config, emitted
    ):
        write_bib(
            isolated_config.BIB_FILE_PATH,
            self._STUB + "\n" + self._BAD + "\n" + self._GOOD,
        )
        bib_reader.read_library()
        out = reported(emitted)
        assert "1 may have been silently dropped" in out


class TestCitekeyProblem:
    @pytest.mark.parametrize(
        "citekey",
        [
            "smith_example_2024",
            "smith2024",
            "ok.with.dots",
            "naive_2024",
            "naïve_2024",  # non-ASCII is a perfectly legal filename
            "UPPER-and-dash_2024",
            "CONSTANT",  # only exactly CON is reserved, not a prefix of it
        ],
    )
    def test_accepts_a_usable_citekey(self, citekey):
        assert bib_reader.citekey_problem(citekey) is None

    @pytest.mark.parametrize(
        "citekey,expected",
        [
            ("smith/2024", "'/'"),  # writes into a subdirectory that doesn't exist
            ("../escape2024", "'/'"),  # escapes content/ entirely
            ("a\\b", "'\\\\'"),  # the Windows separator
            ("doc:legacy", "':'"),  # a drive spec / alternate data stream there
            ("a<b", "'<'"),
            ("a|b", "'|'"),
            ('a"b', "'\"'"),
        ],
    )
    def test_rejects_a_path_hostile_citekey(self, citekey, expected):
        problem = bib_reader.citekey_problem(citekey)
        assert problem is not None
        assert expected in problem

    def test_rejects_a_control_character_without_printing_it(self):
        problem = bib_reader.citekey_problem("a\x01b")
        assert "control character (0x01)" in problem

    @pytest.mark.parametrize("citekey", ["", "   "])
    def test_rejects_an_empty_citekey(self, citekey):
        assert bib_reader.citekey_problem(citekey) == "it is empty"

    @pytest.mark.parametrize("citekey", [".", ".."])
    def test_rejects_a_bare_path_component(self, citekey):
        assert "reserved meaning" in bib_reader.citekey_problem(citekey)

    @pytest.mark.parametrize("citekey", ["trailing.", "trailing "])
    def test_rejects_a_trailing_dot_or_space(self, citekey):
        assert "Windows strips" in bib_reader.citekey_problem(citekey)

    def test_rejects_a_citekey_that_is_not_nfc(self):
        assert "NFC" in bib_reader.citekey_problem(NFD_KEY)
        assert bib_reader.citekey_problem("naïve_2024") is None

    @pytest.mark.parametrize("citekey", ["CON", "con", "NUL", "COM1", "LPT9", "aux.txt"])
    def test_rejects_a_windows_reserved_device_name(self, citekey):
        assert "reserved device name" in bib_reader.citekey_problem(citekey)


class TestReadLibrarySkipsUnusableCitekeys:
    def test_a_path_hostile_entry_is_skipped_and_named(self, isolated_config, emitted):
        write_bib(
            isolated_config.BIB_FILE_PATH,
            """
@article{smith/2024,
  title = {Slash In Key},
  author = {Smith, Jane},
  year = {2024},
}
@article{good_2024,
  title = {Fine},
  author = {Doe, John},
  year = {2024},
}
""",
        )
        refs = bib_reader.read_library().references

        assert [r.citekey for r in refs] == ["good_2024"]
        out = reported(emitted)
        assert "smith/2024" in out
        assert "cannot appear in a filename" in out
        assert "reference manager" in out

    def test_a_traversing_citekey_never_becomes_a_reference(self, isolated_config, emitted):
        write_bib(
            isolated_config.BIB_FILE_PATH,
            """
@article{../escape2024,
  title = {Escapes},
  author = {Smith, Jane},
  year = {2024},
}
""",
        )
        assert bib_reader.read_library().references == []
        assert "escape2024" in reported(emitted)


NFD_KEY = unicodedata.normalize("NFD", "naïve_2024")
REWRITTEN = [
    ('na\\"ive_2024', "naïve_2024", "'\\\\'"),
    ("good\\_2024", "good_2024", "'\\\\'"),
    (NFD_KEY, "naïve_2024", "NFC"),
]


def one_entry(key):
    return (
        f"@article{{{key},\n  title = {{T}},\n  author = {{Doe, John}},\n  year = {{2024}},\n}}\n"
    )


class TestReadLibraryNeverRewritesACitekey:
    @pytest.mark.parametrize(
        "written, earlier, why", REWRITTEN, ids=["accent", "underscore", "nfd"]
    )
    def test_a_latex_or_non_nfc_citekey_is_skipped_and_reported(
        self, isolated_config, emitted, written, earlier, why
    ):
        write_bib(isolated_config.BIB_FILE_PATH, one_entry(written))
        library = bib_reader.read_library()
        assert library.references == []
        assert library.unfilenameable_citekeys == (written,)
        assert library.integrity_problems == {"citekey skipped as unusable as a filename": 1}
        out = reported(emitted)
        assert f"skipping citekey {written!r}" in out
        assert why in out
        assert f"stored this entry as {earlier!r}" in out
        assert "draft dossier apply-renames" in out
        assert "reference manager" in out

    @pytest.mark.parametrize(
        "written, earlier, why", REWRITTEN, ids=["accent", "underscore", "nfd"]
    )
    def test_the_spelling_an_earlier_version_stored_counts_as_seen(
        self, isolated_config, written, earlier, why
    ):
        write_bib(isolated_config.BIB_FILE_PATH, one_entry(written))
        assert bib_reader.read_library().seen_citekeys == {written, earlier}

    def test_the_two_spellings_of_one_key_are_not_duplicates(self, isolated_config):
        write_bib(isolated_config.BIB_FILE_PATH, one_entry(NFD_KEY) + one_entry("naïve_2024"))
        library = bib_reader.read_library()
        assert [ref.citekey for ref in library.references] == ["naïve_2024"]
        assert library.duplicate_citekeys == ()
        assert library.unfilenameable_citekeys == (NFD_KEY,)

    def test_a_key_skipped_for_another_reason_names_no_earlier_spelling(
        self, isolated_config, emitted
    ):
        write_bib(isolated_config.BIB_FILE_PATH, one_entry("smith/2024"))
        assert bib_reader.read_library().seen_citekeys == {"smith/2024"}
        assert "stored this entry" not in reported(emitted)

    def test_a_key_the_old_decoder_could_not_read_names_no_earlier_spelling(
        self, isolated_config, emitted
    ):
        write_bib(isolated_config.BIB_FILE_PATH, one_entry(r"good\;2024"))
        assert bib_reader.read_library().seen_citekeys == {r"good\;2024"}
        assert "stored this entry" not in reported(emitted)


OLD_DECODER_INPUTS = [
    "smith_example_2024",
    "naïve_2024",
    'na\\"ive_2024',
    "good\\_2024",
    NFD_KEY,
    r"good\;2024",
    "smith/2024",
]


class TestAnExistingLedgerStaysCitable:
    def test_no_key_an_earlier_version_stored_is_now_refused(self, isolated_config, ledger_con):
        for key in {bib_parse._decoded(key) for key in OLD_DECODER_INPUTS}:
            problem = citekey_safety.citekey_problem(key)
            if problem is None or "NFC" in problem:
                add_item(key)
        held = ledger.known_citekeys(ledger_con)
        assert held == {"smith_example_2024", "naïve_2024", "good_2024"}
        for key in held:
            assert citekey_safety.citekey_problem(key) is None
            assert citekey_safety.citekey_path(isolated_config.PARSED_DIR, key, ".txt")

    @pytest.mark.parametrize("key", OLD_DECODER_INPUTS)
    def test_the_old_decoder_never_produced_a_key_that_is_not_nfc(self, key):
        assert "NFC" not in (citekey_safety.citekey_problem(bib_parse._decoded(key)) or "")


class TestReadLibrarySkipsCitekeysThatDifferOnlyInCase:
    def test_both_are_skipped_and_each_names_the_other(self, isolated_config, emitted):
        write_bib(
            isolated_config.BIB_FILE_PATH,
            one_entry("good_2024") + one_entry("Good_2024") + one_entry("smith_example_2024"),
        )
        library = bib_reader.read_library()
        assert [ref.citekey for ref in library.references] == ["smith_example_2024"]
        assert library.unfilenameable_citekeys == ("good_2024", "Good_2024")
        assert library.seen_citekeys == {"good_2024", "Good_2024", "smith_example_2024"}
        assert library.integrity_problems == {"citekeys skipped as unusable as a filename": 2}
        out = reported(emitted)
        assert (
            "skipping citekey 'good_2024': it differs only in letter case from 'Good_2024'" in out
        )
        assert (
            "skipping citekey 'Good_2024': it differs only in letter case from 'good_2024'" in out
        )
        assert "Windows or macOS" in out
        assert "stored this entry" not in out

    def test_one_key_written_twice_is_a_duplicate_not_a_case_clash(self, isolated_config, emitted):
        write_bib(isolated_config.BIB_FILE_PATH, one_entry("good_2024") * 2)
        library = bib_reader.read_library()
        assert library.duplicate_citekeys == ("good_2024",)
        assert library.unfilenameable_citekeys == ()
        assert "letter case" not in reported(emitted)

    def test_a_case_twin_of_a_duplicated_key_is_skipped_too(self, isolated_config, emitted):
        write_bib(
            isolated_config.BIB_FILE_PATH, one_entry("good_2024") * 2 + one_entry("Good_2024")
        )
        library = bib_reader.read_library()
        assert library.references == []
        assert library.duplicate_citekeys == ("good_2024",)
        assert library.unfilenameable_citekeys == ("Good_2024",)
        assert "differs only in letter case from 'good_2024'" in reported(emitted)


DUPLICATED_KEY_BIB = """
@article{smith_example_2024,
  title = {First Paper},
  author = {Smith, Jane},
  year = {2024},
}
@article{good_2024,
  title = {Fine},
  author = {Doe, John},
  year = {2024},
}
@article{smith_example_2024,
  title = {Second Paper},
  author = {Smith, Jane},
  year = {2024},
}
"""


class TestReadLibraryRefusesDuplicatedCitekeys:
    def test_neither_entry_under_a_duplicated_key_is_returned(self, isolated_config, emitted):
        write_bib(isolated_config.BIB_FILE_PATH, DUPLICATED_KEY_BIB)
        library = bib_reader.read_library()

        assert [r.citekey for r in library.references] == ["good_2024"]
        assert library.duplicate_citekeys == ("smith_example_2024",)
        out = reported(emitted)
        assert "smith_example_2024" in out
        assert "2 entries" in out

    def test_a_duplicated_key_still_counts_as_named_by_the_bib(self, isolated_config):
        write_bib(isolated_config.BIB_FILE_PATH, DUPLICATED_KEY_BIB)
        library = bib_reader.read_library()
        assert library.seen_citekeys == {"smith_example_2024", "good_2024"}

    def test_a_clean_bib_has_no_duplicates(self, isolated_config, emitted):
        write_bib(
            isolated_config.BIB_FILE_PATH,
            "@article{good_2024,\n  title = {Fine},\n  author = {Doe, John},\n  year = {2024},\n}\n",
        )
        library = bib_reader.read_library()
        assert library.duplicate_citekeys == ()
        assert library.seen_citekeys == {"good_2024"}
        assert "entries" not in reported(emitted)


UNBALANCED_BIB = """
@article{good_2024,
  title = {Good Entry},
  author = {Smith, Jane},
  year = {2024},
}

@article{bad_2024,
  title = {Unbalanced {Braces},
  author = {Doe, John},
  year = {2023},
}
"""


class TestReadLibraryCountsWhatItLost:
    def test_a_dropped_entry_is_counted(self, isolated_config):
        write_bib(isolated_config.BIB_FILE_PATH, UNBALANCED_BIB)
        library = bib_reader.read_library()
        assert library.dropped_entries == 1
        assert library.integrity_problems == {"entry dropped unparsed by bibtexparser": 1}
        assert library.unread == library.integrity_problems

    def test_an_indented_dropped_entry_is_counted(self, isolated_config):
        indented = "".join(f"  {line}\n" for line in UNBALANCED_BIB.strip().splitlines())
        write_bib(isolated_config.BIB_FILE_PATH, indented)
        library = bib_reader.read_library()
        assert [ref.citekey for ref in library.references] == ["good_2024"]
        assert library.dropped_entries == 1
        assert library.unread == {"entry dropped unparsed by bibtexparser": 1}

    def test_a_bom_prefixed_dropped_entry_is_counted(self, isolated_config):
        first, second = UNBALANCED_BIB.strip().split("\n\n")
        write_bib(isolated_config.BIB_FILE_PATH, "\ufeff" + second + "\n\n" + first + "\n")
        library = bib_reader.read_library()
        assert library.dropped_entries == 1
        assert library.unread == {"entry dropped unparsed by bibtexparser": 1}

    def test_a_bom_before_a_good_entry_is_not_a_problem(self, isolated_config):
        write_bib(
            isolated_config.BIB_FILE_PATH,
            "\ufeff@article{good_2024,\n  title = {Fine},\n  year = {2024},\n}\n",
        )
        library = bib_reader.read_library()
        assert [ref.citekey for ref in library.references] == ["good_2024"]
        assert library.integrity_problems == {}

    def test_an_unfilenameable_citekey_is_named_and_counts_as_seen(self, isolated_config):
        write_bib(
            isolated_config.BIB_FILE_PATH,
            "@article{smith/2024,\n  title = {Slash},\n  year = {2024},\n}\n"
            "@article{good_2024,\n  title = {Fine},\n  year = {2024},\n}\n",
        )
        library = bib_reader.read_library()
        assert library.unfilenameable_citekeys == ("smith/2024",)
        assert library.seen_citekeys == {"smith/2024", "good_2024"}
        assert library.integrity_problems == {"citekey skipped as unusable as a filename": 1}

    def test_a_duplicated_key_is_not_also_reported_unfilenameable(self, isolated_config):
        entry = "@article{a/b,\n  title = {T},\n  year = {2024},\n}\n"
        write_bib(isolated_config.BIB_FILE_PATH, entry + entry)
        library = bib_reader.read_library()
        assert library.duplicate_citekeys == ("a/b",)
        assert library.unfilenameable_citekeys == ()
        assert library.integrity_problems == {"citekey shared by more than one entry": 1}
        assert library.unread == {}

    def test_counts_pluralise(self, isolated_config):
        write_bib(
            isolated_config.BIB_FILE_PATH,
            UNBALANCED_BIB.replace("bad_2024", "bad_a")
            + UNBALANCED_BIB.replace("good_2024", "good_b").replace("bad_2024", "bad_b"),
        )
        assert bib_reader.read_library().integrity_problems == {
            "entries dropped unparsed by bibtexparser": 2
        }

    def test_an_ignored_entry_type_is_silently_skipped_not_counted_dropped(
        self, isolated_config, emitted
    ):
        write_bib(
            isolated_config.BIB_FILE_PATH,
            "@software{tool_2024,\n  title = {A Tool},\n  year = {2024},\n}\n"
            "@Online(site_2024,\n  title = {A Site},\n  year = {2024},\n)\n"
            "@article{good_2024,\n  title = {Fine},\n  year = {2024},\n}\n",
        )
        library = bib_reader.read_library()
        assert [ref.citekey for ref in library.references] == ["good_2024"]
        assert library.seen_citekeys == {"good_2024"}
        assert library.dropped_entries == 0
        assert library.integrity_problems == {}
        assert "WARNING" not in reported(emitted)

    def test_an_ignored_entry_type_does_not_hide_a_genuine_drop(self, isolated_config):
        write_bib(
            isolated_config.BIB_FILE_PATH,
            "@software{tool_2024,\n  title = {A Tool},\n  year = {2024},\n}\n" + UNBALANCED_BIB,
        )
        assert bib_reader.read_library().dropped_entries == 1

    def test_a_clean_bib_has_no_problems(self, isolated_config):
        write_bib(
            isolated_config.BIB_FILE_PATH,
            "@article{good_2024,\n  title = {Fine},\n  year = {2024},\n}\n",
        )
        library = bib_reader.read_library()
        assert library.dropped_entries == 0
        assert library.unfilenameable_citekeys == ()
        assert library.integrity_problems == {}


class TestReadLibrary:
    def test_missing_bib_file_raises(self, isolated_config):
        with pytest.raises(FileNotFoundError, match="No bib file"):
            bib_reader.read_library()

    def test_parses_basic_entry(self, isolated_config):
        write_bib(
            isolated_config.BIB_FILE_PATH,
            """
@article{smith_example_2024,
  title = {An {Example} Paper},
  author = {Smith, Jane and Doe, John},
  year = {2024},
  doi = {10.1234/example},
  url = {https://example.com/paper},
}
""",
        )
        refs = bib_reader.read_library().references
        assert len(refs) == 1
        ref = refs[0]
        assert ref.citekey == "smith_example_2024"
        assert ref.item_type == "article"
        assert ref.title == "An Example Paper"
        assert ref.authors == [("Jane", "Smith"), ("John", "Doe")]
        assert ref.year == "2024"
        assert ref.doi == "10.1234/example"
        assert ref.url == "https://example.com/paper"
        assert ref.pdf_path is None

    def test_entry_without_author_has_empty_authors(self, isolated_config):
        write_bib(
            isolated_config.BIB_FILE_PATH,
            """
@misc{noauthor_page_nodate,
  title = {Some Web Page},
}
""",
        )
        refs = bib_reader.read_library().references
        assert refs[0].authors == []
        assert refs[0].year == "n.d."

    def test_entry_with_pdf_file_field(self, isolated_config):
        pdf = isolated_config.BIB_FILE_PATH.parent / "paper.pdf"
        pdf.write_bytes(b"%PDF-1.4")
        write_bib(
            isolated_config.BIB_FILE_PATH,
            """
@article{smith_example_2024,
  title = {An Example Paper},
  author = {Smith, Jane},
  year = {2024},
  file = {paper.pdf:paper.pdf:application/pdf},
}
""",
        )
        refs = bib_reader.read_library().references
        assert refs[0].pdf_path == str(pdf)
        assert refs[0].pdf_resolution == bib_reader.PDF_RESOLVED

    def test_entry_without_file_field_reports_no_file_field(self, isolated_config):
        write_bib(
            isolated_config.BIB_FILE_PATH,
            """
@article{smith_example_2024,
  title = {An Example Paper},
  author = {Smith, Jane},
  year = {2024},
}
""",
        )
        refs = bib_reader.read_library().references
        assert refs[0].pdf_path is None
        assert refs[0].pdf_resolution == bib_reader.PDF_NO_FILE_FIELD

    def test_entry_with_html_only_snapshot_reports_non_pdf_attachment(self, isolated_config):
        html = isolated_config.BIB_FILE_PATH.parent / "page.html"
        html.write_text("<html></html>")
        write_bib(
            isolated_config.BIB_FILE_PATH,
            """
@article{smith_example_2024,
  title = {An Example Paper},
  author = {Smith, Jane},
  year = {2024},
  file = {page.html:page.html:text/html},
}
""",
        )
        refs = bib_reader.read_library().references
        assert refs[0].pdf_path is None
        assert refs[0].pdf_resolution == bib_reader.PDF_NON_PDF_ATTACHMENT

    def test_entry_with_pdf_path_gone_reports_pdf_path_gone(self, isolated_config):
        write_bib(
            isolated_config.BIB_FILE_PATH,
            """
@article{smith_example_2024,
  title = {An Example Paper},
  author = {Smith, Jane},
  year = {2024},
  file = {paper.pdf:paper.pdf:application/pdf},
}
""",
        )
        refs = bib_reader.read_library().references
        assert refs[0].pdf_path is None
        assert refs[0].pdf_resolution == bib_reader.PDF_PATH_GONE

    def test_multiple_entries(self, isolated_config):
        write_bib(
            isolated_config.BIB_FILE_PATH,
            """
@article{one_2024,
  title = {One},
  author = {A, One},
  year = {2024},
}

@article{two_2024,
  title = {Two},
  author = {B, Two},
  year = {2024},
}
""",
        )
        refs = bib_reader.read_library().references
        assert {r.citekey for r in refs} == {"one_2024", "two_2024"}

    def test_no_warning_when_parsed_count_matches_raw_count(self, isolated_config, emitted):
        write_bib(
            isolated_config.BIB_FILE_PATH,
            """
@article{one_2024,
  title = {One},
  author = {A, One},
  year = {2024},
}

@article{two_2024,
  title = {Two},
  author = {B, Two},
  year = {2024},
}
""",
        )
        refs = bib_reader.read_library().references
        out = reported(emitted)
        assert len(refs) == 2
        assert "WARNING" not in out

    def test_no_warning_for_a_real_export_using_string_abbreviations(
        self, isolated_config, emitted
    ):
        write_bib(
            isolated_config.BIB_FILE_PATH,
            """
@string{jmlr = {Journal of Machine Learning Research}}

@article{one_2024,
  title = {One},
  author = {A, One},
  year = {2024},
  journal = jmlr,
}

@article{two_2024,
  title = {Two},
  author = {B, Two},
  year = {2024},
}
""",
        )
        refs = bib_reader.read_library().references
        out = reported(emitted)
        assert len(refs) == 2
        assert "WARNING" not in out

    def test_warns_when_a_malformed_entry_is_silently_dropped(self, isolated_config, emitted):
        write_bib(
            isolated_config.BIB_FILE_PATH,
            """
@article{good_2024,
  title = {Good Entry},
  author = {Smith, Jane},
  year = {2024},
}

@article{bad_2024,
  title = {Unbalanced {Braces},
  author = {Doe, John},
  year = {2023},
}
""",
        )
        refs = bib_reader.read_library().references
        out = reported(emitted)
        assert len(refs) == 1
        assert "WARNING: bibtexparser parsed 1 entries but" in out
        assert "bibliography.bib has 2 @entry block(s)" in out
        assert "1 may have been silently dropped" in out

    def test_unicode_conversion_applied(self, isolated_config):
        write_bib(
            isolated_config.BIB_FILE_PATH,
            r"""
@article{muller_2024,
  title = {{\"U}ber Zwillinge},
  author = {M{\"u}ller, Hans},
  year = {2024},
}
""",
        )
        refs = bib_reader.read_library().references
        assert refs[0].authors == [("Hans", "Müller")]


class TestImporterCollectionsAndRenames:
    TABLE = (
        "@comment{cg-collections v1\n"
        "digital-twin\tDigital Twin\n"
        "digital-twin.dt-platforms\tDT Platforms\n"
        "}\n\n"
    )
    ENTRY = (
        "@incollection{haselbach_dtus_2020,\n"
        "\ttitle = {Digital Twins},\n"
        "\tyear = {2020},\n"
        "\tcg-collections = {digital-twin.dt-platforms, other},\n"
        "}\n"
    )

    def test_reads_cg_collections_and_names(self, isolated_config, emitted):
        write_bib(isolated_config.BIB_FILE_PATH, self.TABLE + self.ENTRY)
        library = bib_reader.read_library()
        assert library.references[0].collections == ("digital-twin.dt-platforms", "other")
        assert library.tables.collection_names == {
            "digital-twin": "Digital Twin",
            "digital-twin.dt-platforms": "DT Platforms",
        }
        assert library.integrity_problems == {}
        assert "WARNING" not in reported(emitted)

    def test_no_table_and_no_field_is_no_collections(self, isolated_config, emitted):
        write_bib(isolated_config.BIB_FILE_PATH, "@article{k_2024, title = {T}}\n")
        library = bib_reader.read_library()
        assert (library.references[0].collections, library.tables.collection_names) == ((), {})
        assert (library.tables.declared_renames, library.integrity_problems) == ({}, {})
        assert reported(emitted) == ""

    def test_unknown_table_version_still_yields_names_and_is_an_integrity_problem(
        self, isolated_config, emitted
    ):
        table = "@comment{cg-collections v2\ndigital-twin\tDigital Twin\tK7Q2ZP1A\n}\n"
        write_bib(isolated_config.BIB_FILE_PATH, table + self.ENTRY)
        library = bib_reader.read_library()
        assert library.tables.collection_names == {"digital-twin": "Digital Twin"}
        assert library.integrity_problems == {
            "cg-collections table v2 (this chitragupta reads v1)": 1
        }
        out = reported(emitted)
        assert "WARNING" in out and "cg-collections v2" in out and "upgrade chitragupta" in out

    def test_skipped_rows_are_warned_about(self, isolated_config, emitted):
        table = "@comment{cg-collections v1\nBad Row\tX\ndigital-twin\tDigital Twin\n}\n"
        write_bib(isolated_config.BIB_FILE_PATH, table + self.ENTRY)
        library = bib_reader.read_library()
        assert library.tables.collection_names == {"digital-twin": "Digital Twin"}
        out = reported(emitted)
        assert "1 row(s) of the cg-collections table skipped" in out
        assert "Bad Row" in out

    def test_groups_without_cg_collections_warns_once(self, isolated_config, emitted):
        body = "".join(
            f"@article{{k{i}_2024, title = {{T}}, groups = {{Shelf > Sub}}}}\n" for i in range(3)
        )
        write_bib(isolated_config.BIB_FILE_PATH, body)
        library = bib_reader.read_library()
        assert library.references[0].collections == ()
        assert library.integrity_problems == {}
        lines = [line for line in reported(emitted).splitlines() if "groups" in line]
        assert len(lines) == 1
        assert "chitragupta-importer" in lines[0]

    def test_groups_beside_cg_collections_is_silent(self, isolated_config, emitted):
        entry = self.ENTRY.replace("\tyear", "\tgroups = {Old},\n\tyear")
        write_bib(isolated_config.BIB_FILE_PATH, self.TABLE + entry)
        bib_reader.read_library()
        assert "groups" not in reported(emitted)

    def test_cg_renames_block_read_and_unsafe_keys_skipped(self, isolated_config, emitted):
        block = (
            "@comment{cg-renames v1\n"
            "lehner_pattern_2023-1\tlehner_pattern_2023\n"
            "bad/old\tfine_2024\n"
            "fine_old_2024\tbad/new\n"
            "}\n"
        )
        write_bib(isolated_config.BIB_FILE_PATH, block + self.ENTRY)
        library = bib_reader.read_library()
        assert library.tables.declared_renames == {"lehner_pattern_2023-1": "lehner_pattern_2023"}
        assert "2 row(s) of the cg-renames table skipped" in reported(emitted)

    def test_unknown_renames_version_is_an_integrity_problem(self, isolated_config, emitted):
        block = "@comment{cg-renames v9\nold_2024\tnew_2024\n}\n"
        write_bib(isolated_config.BIB_FILE_PATH, block + self.ENTRY)
        library = bib_reader.read_library()
        assert library.tables.declared_renames == {"old_2024": "new_2024"}
        assert library.integrity_problems == {"cg-renames table v9 (this chitragupta reads v1)": 1}

    def test_the_comment_blocks_are_not_counted_as_dropped_entries(self, isolated_config, emitted):
        write_bib(isolated_config.BIB_FILE_PATH, self.TABLE + self.ENTRY)
        assert bib_reader.read_library().dropped_entries == 0

    def test_old_collections_field_setting_prints_one_line(
        self, isolated_config, monkeypatch, emitted
    ):
        from chitragupta.core import config

        monkeypatch.setattr(config, "LEGACY_COLLECTIONS_FIELD", True)
        write_bib(isolated_config.BIB_FILE_PATH, self.ENTRY)
        bib_reader.read_library()
        lines = [line for line in reported(emitted).splitlines() if "collections_field" in line]
        assert len(lines) == 1 and "no longer read" in lines[0]
