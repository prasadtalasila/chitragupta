import tarfile
import tomllib
from pathlib import Path

import pytest

from chitragupta.core import acronyms
from chitragupta.core import config
from chitragupta.core.draft import dossier
from chitragupta.core.draft.dossier._rollback import take_webapp_snapshot
from chitragupta.core.draft.dossier import (
    _acronyms,
    _brief,
    _citekeys,
    _draft_fingerprint,
    _drift,
    _evidence_check,
    _prune,
    _retrieval,
    _citekey_tokens,
    _sections,
    _status,
)
from chitragupta.core.draft.dossier import archive as _archive
from tests.conftest import REPO_ROOT
from tests.kits.corpus import read_under_a_held_write_lock, WRITE_LOCK_HOLD
from tests.kits.draft import (
    ATTRIBUTED_DRAFT,
    fill_dossier as _fill_dossier,
    OVERLAP_QUOTE,
    OVERLAP_RESTATED,
    OVERLAP_REWORDED,
    prune_fixture,
    RESTATED_BLOCK as _RESTATED_BLOCK,
    retrieval_cost,
    REWORDED_BLOCK as _REWORDED_BLOCK,
    seed_corpus as _seed_corpus,
    seed_ledger_citekeys as _seed_ledger,
    TWO_BLOCKS as _TWO_BLOCKS,
    write_glossary as _write_glossary,
)


@pytest.fixture
def draft(dossier_draft):
    return dossier_draft


class TestDossierDir:
    def test_mirrors_a_nested_draft_path(self, draft):
        assert dossier.dossier_dir(draft) == config.DOSSIERS_DIR / "dt-for-engineers" / "survey"

    def test_mirrors_a_flat_draft_path(self, isolated_config):
        config.DRAFTS_DIR.mkdir(parents=True)
        flat = config.DRAFTS_DIR / "survey.md"
        flat.write_text("# x\n")
        assert dossier.dossier_dir(flat) == config.DOSSIERS_DIR / "survey"

    def test_a_tex_draft_mirrors_the_same_way(self, isolated_config):
        config.DRAFTS_DIR.mkdir(parents=True)
        tex = config.DRAFTS_DIR / "thesis.tex"
        tex.write_text("\\section{x}\n")
        assert dossier.dossier_dir(tex) == config.DOSSIERS_DIR / "thesis"

    def test_a_draft_outside_the_drafts_dir_is_refused(self, isolated_config, tmp_path):
        stray = tmp_path / "elsewhere.md"
        stray.write_text("# x\n")
        with pytest.raises(dossier.DossierError, match="not under"):
            dossier.dossier_dir(stray)

    def test_a_dossier_dir_that_escapes_the_content_tree_is_refused(
        self, isolated_config, tmp_path
    ):
        config.DRAFTS_DIR.mkdir(parents=True, exist_ok=True)
        config.DOSSIERS_DIR.mkdir(parents=True, exist_ok=True)
        outside = tmp_path / "elsewhere"
        outside.mkdir()
        (config.DOSSIERS_DIR / "topic").symlink_to(outside)

        draft = config.DRAFTS_DIR / "topic" / "survey.md"
        draft.parent.mkdir(parents=True)
        draft.write_text("# x\n")

        with pytest.raises(dossier.DossierError, match="outside"):
            dossier.dossier_dir(draft)

    def test_find_draft_is_the_inverse(self, draft):
        assert dossier.find_draft(dossier.dossier_dir(draft)) == draft

    def test_find_draft_returns_none_when_the_draft_is_gone(self, draft):
        target = dossier.dossier_dir(draft)
        draft.unlink()
        assert dossier.find_draft(target) is None

    def test_find_draft_keeps_a_dot_in_the_name(self, draft):
        dotted = draft.with_name("notes.v2.md")
        dotted.write_text("x", encoding="utf-8")
        draft.with_name("notes.md").write_text("another", encoding="utf-8")
        assert dossier.find_draft(dossier.dossier_dir(dotted)) == dotted

    def test_find_draft_finds_a_tex_draft(self, isolated_config):
        config.DRAFTS_DIR.mkdir(parents=True)
        tex = config.DRAFTS_DIR / "thesis.tex"
        tex.write_text("\\section{x}\n")
        assert dossier.find_draft(config.DOSSIERS_DIR / "thesis") == tex

    def test_draft_name_is_the_path_under_drafts_without_a_suffix(self, draft):
        assert dossier.draft_name(draft) == "dt-for-engineers/survey"


class TestSections:
    def test_line_ranges_run_to_the_next_heading(self):
        outline = dossier.sections("# Title\n\nintro\n\n## One\n\na\n\n## Two\n\nb\n")
        assert [(s.title, s.start, s.end) for s in outline] == [
            ("Title", 1, 4),
            ("One", 5, 8),
            ("Two", 9, 11),
        ]

    def test_the_last_section_runs_to_the_end_of_the_file(self):
        (last,) = dossier.sections("## Only\n\na\nb\nc\n")
        assert (last.start, last.end, last.lines) == (1, 5, 5)

    def test_heading_levels_are_recorded(self):
        outline = dossier.sections("# A\n## B\n### C\n")
        assert [s.level for s in outline] == [1, 2, 3]

    def test_a_hash_comment_inside_a_fenced_block_is_not_a_heading(self):
        text = (
            "# Tutorial\n\n```bash\n# Step 1: make the folder\nmkdir pot\n```\n\n## Real heading\n"
        )
        assert [s.title for s in dossier.sections(text)] == ["Tutorial", "Real heading"]

    def test_a_tilde_fence_is_tracked_too(self):
        text = "# T\n\n~~~python\n# not a heading\n~~~\n\n## Real\n"
        assert [s.title for s in dossier.sections(text)] == ["T", "Real"]

    def test_a_longer_fence_holds_a_shorter_one(self):
        text = "# T\n\n````markdown\n```bash\n# Setup\n```\n````\n\nafter\n\n## Real\n\nx\n"
        assert [(s.title, s.start, s.end) for s in dossier.sections(text)] == [
            ("T", 1, 10),
            ("Real", 11, 13),
        ]

    def test_a_fence_line_with_an_info_string_does_not_close_a_fence(self):
        text = "# T\n\n```\n```python\n# not a heading\n```\n\n## Real\n"
        assert [s.title for s in dossier.sections(text)] == ["T", "Real"]

    def test_a_tilde_line_does_not_close_a_backtick_fence(self):
        text = "# T\n\n```\n~~~\n# not a heading\n```\n\n## Real\n"
        assert [s.title for s in dossier.sections(text)] == ["T", "Real"]

    def test_an_indented_fence_in_a_list_is_tracked(self):
        text = "# T\n\n- item\n\n  ```bash\n  # not a heading\n  ```\n\n## Real\n"
        assert [s.title for s in dossier.sections(text)] == ["T", "Real"]

    def test_latex_sectioning_commands_are_recognised(self):
        text = "\\chapter{Ch}\ntext\n\\section{Sec}\nmore\n\\subsection{Sub}\n"
        outline = dossier.sections(text)
        assert [(s.title, s.level) for s in outline] == [
            ("Ch", 1),
            ("Sec", 2),
            ("Sub", 3),
        ]

    @pytest.mark.parametrize(
        "text, title",
        [
            pytest.param(
                "\\section{The \\emph{twin} problem}\n",
                "The \\emph{twin} problem",
                id="a latex title containing braces keeps its whole title",
            ),
            pytest.param(
                "\\section{Architecture}\\label{sec:arch}\n",
                "Architecture",
                id="a trailing label is not swallowed into the title",
            ),
            pytest.param(
                "\\section{A title that wraps\n",
                "A title that wraps",
                id="an unterminated latex title still yields a section",
            ),
            pytest.param(
                "## Balanced ##\n", "Balanced", id="a closing hash run is stripped from the title"
            ),
        ],
    )
    def test_a_title_is_read_whole(self, text, title):
        (only,) = dossier.sections(text)
        assert only.title == title

    def test_a_section_command_inside_verbatim_is_not_a_heading(self):
        text = (
            "\\section{Real}\n"
            "\\begin{lstlisting}\n"
            "\\section{Not real}\n"
            "\\end{lstlisting}\n"
            "\\section{Also real}\n"
        )
        assert [s.title for s in dossier.sections(text)] == ["Real", "Also real"]

    def test_a_setext_heading_is_a_section_at_the_level_pandoc_gives_it(self):
        text = "Title\n=====\n\nintro\n\nOne\n---\n\na\n\n## Two\n\nb\n"
        outline = dossier.sections(text)
        assert [(s.title, s.level, s.start, s.end) for s in outline] == [
            ("Title", 1, 1, 5),
            ("One", 2, 6, 10),
            ("Two", 2, 11, 13),
        ]

    @pytest.mark.parametrize(
        "text",
        [
            "---\ntitle: T\n\nabstract: A\n---\n\n## Real\n",
            "## Real\n\nA wrapped\nline\n---\n",
            "## Real\n\n```\nCode\n---\n```\n",
            "## Real\n\n# Hash\n---\n",
        ],
    )
    def test_a_line_over_a_rule_is_a_section_only_where_pandoc_reads_a_heading(self, text):
        assert [s.title for s in dossier.sections(text)] == ["Real"] + (
            ["Hash"] if "# Hash" in text else []
        )

    def test_a_draft_with_no_headings_yields_nothing(self):
        assert dossier.sections("just prose\nover two lines\n") == []

    def test_a_fence_heavy_tutorial_outlines_cleanly(self):
        fixture = REPO_ROOT / "tests" / "fixtures" / "dossier" / "fence-heavy-tutorial.md"
        titles = [s.title for s in dossier.sections(fixture.read_text(encoding="utf-8"))]
        assert titles == [
            "Build a Digital Twin for a Potted Plant",
            "Step 1: Create the project folder",
            "Step 2: Simulate the pot",
            "Step 3: Write the digital twin",
            "Step 4: Close the loop",
            "Step 5: Run it",
            "Step 6: Change the twin's behavior without touching the pot",
            "What you built",
            "Where to go next",
            "References",
        ]


class TestInit:
    def test_writes_every_dossier_file(self, draft):
        dossier.init(draft, "survey")
        target = dossier.dossier_dir(draft)
        assert {p.name for p in target.iterdir()} == {"README.md", *dossier.FILES}

    def test_is_idempotent_and_does_not_clobber_filled_in_files(self, draft):
        dossier.init(draft, "survey")
        evidence = dossier.dossier_dir(draft) / "evidence.md"
        evidence.write_text("# Kept evidence\n\n## `talasila_composable_2025`\n")
        written = dossier.init(draft, "survey")
        assert written == []
        assert "talasila_composable_2025" in evidence.read_text()

    def test_replaces_only_a_deleted_file(self, draft):
        dossier.init(draft, "survey")
        (dossier.dossier_dir(draft) / "steering.md").unlink()
        written = dossier.init(draft, "survey")
        assert [p.name for p in written] == ["steering.md"]

    def test_records_the_corpus_fingerprint(self, draft):
        _seed_ledger(["a_one_2020", "b_two_2021"])
        dossier.init(draft, "survey")
        recorded = dossier.recorded_corpus(dossier.dossier_dir(draft))
        assert recorded == (2, dossier.digest({"a_one_2020", "b_two_2021"}))

    def test_says_so_when_there_is_no_ledger_to_fingerprint(self, draft):
        dossier.init(draft, "survey")
        scope = (dossier.dossier_dir(draft) / "scope.md").read_text()
        assert "not recorded" in scope
        assert dossier.recorded_corpus(dossier.dossier_dir(draft)) is None

    def test_the_genre_reaches_the_dossier(self, draft):
        dossier.init(draft, "thesis-chapter")
        assert "genre: thesis-chapter" in (dossier.dossier_dir(draft) / "scope.md").read_text()

    def test_scope_carries_a_language_line_marked_unsettled(self, draft):
        dossier.init(draft, "survey")
        scope = (dossier.dossier_dir(draft) / "scope.md").read_text()
        assert "- language: not settled" in scope
        assert "en-GB" in scope

    def test_outline_is_opt_in(self, draft):
        dossier.init(draft, "survey")
        assert not (dossier.dossier_dir(draft) / "outline.md").exists()

    def test_outline_true_writes_outline_md(self, draft):
        dossier.init(draft, "survey", outline=True)
        assert (dossier.dossier_dir(draft) / "outline.md").is_file()

    def test_outline_true_does_not_clobber_a_filled_in_outline_md(self, draft):
        dossier.init(draft, "survey", outline=True)
        path = dossier.dossier_dir(draft) / "outline.md"
        path.write_text("## Real section\n\nbrief: real content\n")
        written = dossier.init(draft, "survey", outline=True)
        assert written == []
        assert "Real section" in path.read_text()


class TestGlossaryTerms:
    def test_returns_empty_dict_without_a_dossier(self, draft):
        assert dossier.glossary_terms(draft) == {}

    def test_the_shipped_placeholder_has_no_terms(self, draft):
        dossier.init(draft, "survey")
        assert dossier.glossary_terms(draft) == {}

    def test_returns_empty_when_scope_has_no_glossary_heading_at_all(self, draft):
        dossier.init(draft, "survey")
        scope = dossier.dossier_dir(draft) / "scope.md"
        scope.write_text(scope.read_text().replace("## Glossary", "## Not a glossary"))
        assert dossier.glossary_terms(draft) == {}

    def test_a_bullet_with_no_definition_text_is_skipped(self, draft):
        dossier.init(draft, "survey")
        _write_glossary(
            draft,
            "- **DTaaS** --\n- **FMU** -- Functional Mock-up Unit.",
        )
        assert dossier.glossary_terms(draft) == {"FMU": "Functional Mock-up Unit."}

    def test_parses_a_single_bullet(self, draft):
        dossier.init(draft, "survey")
        _write_glossary(draft, "- **DTaaS** -- Digital Twin as a Service.")
        assert dossier.glossary_terms(draft) == {"DTaaS": "Digital Twin as a Service."}

    def test_parses_several_bullets(self, draft):
        dossier.init(draft, "survey")
        _write_glossary(
            draft,
            "- **DTaaS** -- Digital Twin as a Service.\n"
            "- **FMU** -- Functional Mock-up Unit, the packaging format "
            "co-simulation tools exchange.",
        )
        terms = dossier.glossary_terms(draft)
        assert terms["DTaaS"] == "Digital Twin as a Service."
        assert terms["FMU"].startswith("Functional Mock-up Unit")

    def test_a_definition_can_run_to_several_lines(self, draft):
        dossier.init(draft, "survey")
        _write_glossary(
            draft,
            "- **Twin state** -- the digital object's current best\n"
            "  estimate of the physical twin's condition. *Estimate*, not\n"
            "  *reading*: it may include quantities no sensor measures.",
        )
        terms = dossier.glossary_terms(draft)
        assert terms["Twin state"].startswith("the digital object's current best")
        assert "*Estimate*, not" in terms["Twin state"]

    def test_a_hand_typed_line_that_does_not_match_is_skipped_not_an_error(self, draft):
        dossier.init(draft, "survey")
        _write_glossary(draft, "DTaaS: Digital Twin as a Service (no bullet)")
        assert dossier.glossary_terms(draft) == {}

    def test_stops_at_the_next_heading(self, draft):
        dossier.init(draft, "survey")
        scope = dossier.dossier_dir(draft) / "scope.md"
        _write_glossary(draft, "- **DTaaS** -- Digital Twin as a Service.")
        scope.write_text(
            scope.read_text() + "\n## Not glossary\n\n- **Not a term** -- should not appear.\n"
        )
        assert dossier.glossary_terms(draft) == {"DTaaS": "Digital Twin as a Service."}


class TestSuggestAcronyms:
    def test_returns_empty_without_a_dossier(self, draft):
        assert _acronyms.suggest_acronyms(draft) == {}

    def test_delegates_to_acronyms_suggest_with_this_drafts_glossary(self, draft, monkeypatch):
        monkeypatch.setattr(
            acronyms,
            "load_vocabulary",
            lambda: {"PDF": "Portable Document Format"},
        )
        dossier.init(draft, "survey")
        _write_glossary(draft, "- **DTaaS** -- Digital Twin as a Service.")
        assert _acronyms.suggest_acronyms(draft) == {"DTaaS": "Digital Twin as a Service."}

    def test_finds_a_candidate_only_present_in_the_drafts_own_prose(self, draft, monkeypatch):
        monkeypatch.setattr(acronyms, "load_vocabulary", lambda: {})
        dossier.init(draft, "survey")
        draft.write_text(
            draft.read_text(encoding="utf-8")
            + "\nThe **Digital Twin Prototype (DTP)** is introduced here.\n",
            encoding="utf-8",
        )
        assert _acronyms.suggest_acronyms(draft) == {"DTP": "Digital Twin Prototype"}

    def test_the_glossary_wins_over_conflicting_body_prose(self, draft, monkeypatch):
        monkeypatch.setattr(acronyms, "load_vocabulary", lambda: {})
        dossier.init(draft, "survey")
        _write_glossary(draft, "- **Digital twin (DT)** -- the deliberate record.")
        draft.write_text(
            draft.read_text(encoding="utf-8")
            + "\nSome prose calls it the Digital Twin System (DT) instead.\n",
            encoding="utf-8",
        )
        assert _acronyms.suggest_acronyms(draft) == {"DT": "Digital twin"}


class TestApplySuggestions:
    def test_refuses_to_write_when_the_user_path_is_unset(self, draft, tmp_path, monkeypatch):
        vendored = tmp_path / "vendored.toml"
        monkeypatch.setattr(config, "ACRONYMS_DEFAULT_PATH", vendored)
        monkeypatch.setattr(config, "ACRONYMS_PATH", vendored)
        monkeypatch.setattr(acronyms, "load_vocabulary", lambda: {})
        dossier.init(draft, "survey")
        _write_glossary(draft, "- **DTaaS** -- Digital Twin as a Service.")

        with pytest.raises(_acronyms.NoUserAcronymsFile):
            _acronyms.apply_suggestions(draft)

    def test_creates_the_user_file_and_writes_new_candidates(self, draft, tmp_path, monkeypatch):
        user_path = tmp_path / "content" / "acronyms.toml"
        monkeypatch.setattr(acronyms, "load_vocabulary", lambda: {})
        monkeypatch.setattr(config, "ACRONYMS_PATH", user_path)
        dossier.init(draft, "survey")
        _write_glossary(draft, "- **DTaaS** -- Digital Twin as a Service.")

        written = _acronyms.apply_suggestions(draft)

        assert written == {"DTaaS": "Digital Twin as a Service."}
        assert user_path.is_file()
        assert 'DTaaS = "Digital Twin as a Service."' in user_path.read_text()

    def test_appends_without_duplicating_an_existing_entry(self, draft, tmp_path, monkeypatch):
        user_path = tmp_path / "content" / "acronyms.toml"
        user_path.parent.mkdir(parents=True, exist_ok=True)
        user_path.write_text('FMU = "Functional Mock-up Unit"\n', encoding="utf-8")
        monkeypatch.setattr(acronyms, "load_vocabulary", lambda: {"FMU": "Functional Mock-up Unit"})
        monkeypatch.setattr(config, "ACRONYMS_PATH", user_path)
        dossier.init(draft, "survey")
        _write_glossary(
            draft,
            "- **FMU** -- Functional Mock-up Unit.\n- **DTaaS** -- Digital Twin as a Service.",
        )

        written = _acronyms.apply_suggestions(draft)

        assert written == {"DTaaS": "Digital Twin as a Service."}
        text = user_path.read_text()
        assert text.count("FMU") == 1
        assert 'DTaaS = "Digital Twin as a Service."' in text

    def test_a_second_apply_with_nothing_new_writes_nothing(self, draft, tmp_path, monkeypatch):
        user_path = tmp_path / "content" / "acronyms.toml"
        monkeypatch.setattr(acronyms, "load_vocabulary", lambda: {})
        monkeypatch.setattr(config, "ACRONYMS_PATH", user_path)
        dossier.init(draft, "survey")
        _write_glossary(draft, "- **DTaaS** -- Digital Twin as a Service.")
        _acronyms.apply_suggestions(draft)
        monkeypatch.setattr(
            acronyms, "load_vocabulary", lambda: {"DTaaS": "Digital Twin as a Service."}
        )
        text_after_first_apply = user_path.read_text()

        written = _acronyms.apply_suggestions(draft)

        assert written == {}
        assert user_path.read_text() == text_after_first_apply

    def test_escapes_a_quote_or_backslash_in_the_expansion(self, draft, tmp_path, monkeypatch):
        user_path = tmp_path / "content" / "acronyms.toml"
        monkeypatch.setattr(acronyms, "load_vocabulary", lambda: {})
        monkeypatch.setattr(config, "ACRONYMS_PATH", user_path)
        dossier.init(draft, "survey")
        _write_glossary(draft, r'- **JIT** -- the "just-in-time" pattern, C:\path style.')

        written = _acronyms.apply_suggestions(draft)

        expected = 'the "just-in-time" pattern, C:\\path style.'
        assert written == {"JIT": expected}
        with user_path.open("rb") as handle:
            assert tomllib.load(handle) == {"JIT": expected}

    def test_a_wrapped_definition_is_written_on_one_line(self, draft, tmp_path, monkeypatch):
        user_path = tmp_path / "content" / "acronyms.toml"
        monkeypatch.setattr(acronyms, "load_vocabulary", lambda: {})
        monkeypatch.setattr(config, "ACRONYMS_PATH", user_path)
        dossier.init(draft, "survey")
        _write_glossary(draft, "- **XYZT** -- an extended yield\n  tracking method.")

        written = _acronyms.apply_suggestions(draft)

        assert written == {"XYZT": "an extended yield tracking method."}
        with user_path.open("rb") as handle:
            assert tomllib.load(handle) == written

    def test_a_user_file_that_is_not_toml_is_refused_and_left(self, draft, tmp_path, monkeypatch):
        user_path = tmp_path / "content" / "acronyms.toml"
        user_path.parent.mkdir(parents=True, exist_ok=True)
        user_path.write_text("FMU = \n", encoding="utf-8")
        monkeypatch.setattr(acronyms, "load_vocabulary", lambda: {})
        monkeypatch.setattr(config, "ACRONYMS_PATH", user_path)
        dossier.init(draft, "survey")
        _write_glossary(draft, "- **DTaaS** -- Digital Twin as a Service.")

        with pytest.raises(dossier.DossierError, match="would not be valid TOML"):
            _acronyms.apply_suggestions(draft)

        assert user_path.read_text(encoding="utf-8") == "FMU = \n"


class TestKnownCitekeys:
    def test_returns_none_without_a_ledger(self, isolated_config):
        assert dossier.known_citekeys() is None

    def test_returns_none_for_a_ledger_that_is_not_a_database(self, isolated_config):
        config.LEDGER_PATH.parent.mkdir(parents=True, exist_ok=True)
        config.LEDGER_PATH.write_text("not sqlite")
        assert dossier.known_citekeys() is None

    def test_an_empty_ledger_is_a_set_not_none(self, isolated_config):
        _seed_ledger([])
        assert dossier.known_citekeys() == set()

    def test_it_waits_out_a_writers_commit_window(self, isolated_config):
        _seed_ledger(["a_one_2020", "b_two_2021"])

        citekeys, waited = read_under_a_held_write_lock(dossier.known_citekeys)

        assert citekeys == {"a_one_2020", "b_two_2021"}  # not None
        assert waited >= WRITE_LOCK_HOLD / 2

    def test_the_digest_ignores_insertion_order(self):
        assert dossier.digest({"b", "a"}) == dossier.digest({"a", "b"})


class TestStatus:
    def test_reports_a_missing_dossier_without_raising(self, draft):
        report = _status.status(draft)
        assert report.files
        assert not any(f.present for f in report.files)

    def test_counts_entries_per_file(self, draft):
        dossier.init(draft, "survey")
        target = dossier.dossier_dir(draft)
        (target / "evidence.md").write_text(
            "# Kept evidence\n\n## `a_one_2020`\n\n- relevance: x\n\n"
            "## `b_two_2021`\n\n- relevance: y\n"
        )
        (target / "rejected.md").write_text(
            "# Rejected\n\n| citekey | query | why |\n|---|---|---|\n"
            "| `c_three_2022` | q | off-topic |\n"
        )
        by_name = {f.name: f for f in _status.status(draft).files}
        assert by_name["evidence.md"].entries == 2
        assert by_name["rejected.md"].entries == 1

    def test_a_skeleton_file_counts_as_empty(self, draft):
        dossier.init(draft, "survey")
        by_name = {f.name: f for f in _status.status(draft).files}
        assert by_name["evidence.md"].entries == 0
        assert by_name["rejected.md"].entries == 0
        assert by_name["steering.md"].entries == 0

    def test_the_outline_comes_back_with_the_status(self, draft):
        dossier.init(draft, "survey")
        assert [s.title for s in _status.status(draft).outline] == [
            "A survey",
            "1. First",
            "2. Second",
        ]

    def test_drift_is_flagged_when_the_corpus_moves(self, draft):
        _seed_ledger(["a_one_2020"])
        dossier.init(draft, "survey")
        _seed_ledger(["b_two_2021"])
        report = _status.status(draft)
        assert report.drifted
        assert report.recorded[0] == 1
        assert report.current[0] == 2

    def test_an_unchanged_corpus_does_not_drift(self, draft):
        _seed_ledger(["a_one_2020"])
        dossier.init(draft, "survey")
        assert not _status.status(draft).drifted

    def test_citekeys_nowhere_in_the_dossier_are_named(self, draft):
        _seed_ledger(["a_one_2020", "b_two_2021"])
        dossier.init(draft, "survey")
        target = dossier.dossier_dir(draft)
        (target / "evidence.md").write_text("# Kept\n\n## `a_one_2020`\n")
        assert _status.status(draft).unconsidered == {"b_two_2021"}

    def test_a_rejected_citekey_counts_as_considered(self, draft):
        _seed_ledger(["a_one_2020", "b_two_2021"])
        dossier.init(draft, "survey")
        target = dossier.dossier_dir(draft)
        (target / "rejected.md").write_text(
            "| citekey | query | why |\n|---|---|---|\n| `b_two_2021` | q | off-topic |\n"
        )
        assert "b_two_2021" not in _status.status(draft).unconsidered

    def test_backticked_prose_is_not_mistaken_for_a_citekey(self, draft):
        dossier.init(draft, "survey")
        (dossier.dossier_dir(draft) / "evidence.md").write_text(
            "# Kept\n\nRun `status` with `--force` on `content`.\n"
        )
        assert _citekeys.cited_citekeys(dossier.dossier_dir(draft)) == set()

    def test_a_separator_is_what_distinguishes_a_citekey_from_prose(self, draft):
        dossier.init(draft, "survey")
        (dossier.dossier_dir(draft) / "evidence.md").write_text(
            "# Kept\n\n"
            "Real: `talasila_composable_2025`, `zech_digital-twins-as--service_2024`.\n"
            "Prose: `status`, `--force`, `content`, `md`.\n"
        )
        assert _citekeys.cited_citekeys(dossier.dossier_dir(draft)) == {
            "talasila_composable_2025",
            "zech_digital-twins-as--service_2024",
        }

    def test_drift_is_unavailable_rather_than_fatal_without_a_ledger(self, draft):
        dossier.init(draft, "survey")
        report = _status.status(draft)
        assert report.current is None
        assert not report.drifted

    def test_accepts_the_dossier_directory_as_well_as_the_draft(self, draft):
        dossier.init(draft, "survey")
        report = _status.status(dossier.dossier_dir(draft))
        assert report.draft == draft

    def test_reports_a_dossier_that_outlived_its_draft(self, draft):
        dossier.init(draft, "survey")
        draft.unlink()
        report = _status.status(dossier.dossier_dir(draft))
        assert report.draft is None
        assert report.outline == []


class TestList:
    def test_finds_every_dossier(self, draft, isolated_config):
        other = config.DRAFTS_DIR / "other.md"
        other.write_text("# other\n")
        dossier.init(draft, "survey")
        dossier.init(other, "tutorial")
        assert dossier.all_dossiers() == [
            config.DOSSIERS_DIR / "dt-for-engineers" / "survey",
            config.DOSSIERS_DIR / "other",
        ]

    def test_leaves_out_the_dossier_copies_snapshots_hold(self, draft, isolated_config):
        dossier.init(draft, "survey")
        take_webapp_snapshot(draft, "edit")
        take_webapp_snapshot(draft, "edit")
        assert dossier.all_dossiers() == [config.DOSSIERS_DIR / "dt-for-engineers" / "survey"]
        assert [e["name"] for e in dossier.build_dossier_list()["dossiers"]] == [
            "dt-for-engineers/survey"
        ]

    def test_no_dossiers_directory_is_not_an_error(self, isolated_config):
        assert dossier.all_dossiers() == []


class TestExport:
    def test_bundles_the_draft_and_its_dossier(self, draft):
        dossier.init(draft, "survey")
        names = {name for _, name in _archive.bundle_members([], with_rendered=False)}
        assert "drafts/dt-for-engineers/survey.md" in names
        assert "dossiers/dt-for-engineers/survey/scope.md" in names

    def test_rendered_output_is_opt_in(self, draft):
        config.RENDERED_DIR.mkdir(parents=True)
        (config.RENDERED_DIR / "survey.pdf").write_bytes(b"%PDF")
        assert not any(
            name.startswith("rendered/")
            for _, name in _archive.bundle_members([], with_rendered=False)
        )
        assert any(
            name.startswith("rendered/")
            for _, name in _archive.bundle_members([], with_rendered=True)
        )

    def test_a_name_selects_the_rendered_output_of_a_nested_draft(self, draft):
        rendered = config.RENDERED_DIR / "dt-for-engineers"
        rendered.mkdir(parents=True)
        (rendered / "survey.pdf").write_bytes(b"%PDF")
        names = {
            name for _, name in _archive.bundle_members(["dt-for-engineers"], with_rendered=True)
        }
        assert "rendered/dt-for-engineers/survey.pdf" in names

    def test_a_name_selects_a_drafts_evidence_sidecar(self, draft):
        rendered = config.RENDERED_DIR / "dt-for-engineers"
        rendered.mkdir(parents=True)
        (rendered / "survey.evidence.pdf").write_bytes(b"%PDF")
        (rendered / "survey.evidence.md").write_text("# Evidence\n")
        names = {
            name
            for _, name in _archive.bundle_members(["dt-for-engineers/survey"], with_rendered=True)
        }
        assert "rendered/dt-for-engineers/survey.evidence.pdf" in names
        assert "rendered/dt-for-engineers/survey.evidence.md" in names

    def test_a_rendered_draft_whose_stem_merely_contains_a_dot_still_matches_itself(self, draft):
        rendered = config.RENDERED_DIR / "dt-for-engineers"
        rendered.mkdir(parents=True)
        (rendered / "survey.v2.pdf").write_bytes(b"%PDF")
        names = {
            name
            for _, name in _archive.bundle_members(
                ["dt-for-engineers/survey.v2"], with_rendered=True
            )
        }
        assert "rendered/dt-for-engineers/survey.v2.pdf" in names

    def test_a_name_selects_one_topic_directory(self, draft, isolated_config):
        other = config.DRAFTS_DIR / "unrelated.md"
        other.write_text("# other\n")
        dossier.init(draft, "survey")
        dossier.init(other, "tutorial")
        names = {
            name for _, name in _archive.bundle_members(["dt-for-engineers"], with_rendered=False)
        }
        assert "drafts/dt-for-engineers/survey.md" in names
        assert "dossiers/dt-for-engineers/survey/scope.md" in names
        assert not any("unrelated" in name for name in names)

    def test_a_name_can_be_a_single_flat_draft(self, isolated_config):
        config.DRAFTS_DIR.mkdir(parents=True)
        (config.DRAFTS_DIR / "survey.md").write_text("# s\n")
        (config.DRAFTS_DIR / "tutorial.md").write_text("# t\n")
        names = {name for _, name in _archive.bundle_members(["survey"], with_rendered=False)}
        assert names == {"drafts/survey.md"}

    def _review_reports(self, topic="dt-for-engineers"):
        directory = config.REVIEW_DIR / topic
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "survey.provenance.md").write_text("# p\n")
        (directory / "survey.verbatim.md").write_text("# v\n")
        (directory / "survey.provenance.pdf").write_bytes(b"%PDF")
        return directory

    def test_review_reports_are_bundled_by_default(self, draft):
        self._review_reports()
        names = {name for _, name in _archive.bundle_members([], with_rendered=False)}
        assert "review/dt-for-engineers/survey.provenance.md" in names
        assert "review/dt-for-engineers/survey.verbatim.md" in names

    def test_their_renders_are_opt_in_like_every_other_pdf(self, draft):
        self._review_reports()
        default = {name for _, name in _archive.bundle_members([], with_rendered=False)}
        opted_in = {name for _, name in _archive.bundle_members([], with_rendered=True)}
        assert "review/dt-for-engineers/survey.provenance.pdf" not in default
        assert "review/dt-for-engineers/survey.provenance.pdf" in opted_in

    def test_a_versioned_draft_name_survives_the_aid_suffix_strip(self, isolated_config):
        config.DRAFTS_DIR.mkdir(parents=True, exist_ok=True)
        (config.DRAFTS_DIR / "survey.v2.md").write_text("# s\n")
        config.REVIEW_DIR.mkdir(parents=True, exist_ok=True)
        (config.REVIEW_DIR / "survey.v2.provenance.md").write_text("# p\n")

        names = {name for _, name in _archive.bundle_members(["survey.v2"], with_rendered=False)}

        assert names == {"drafts/survey.v2.md", "review/survey.v2.provenance.md"}

    def test_a_file_in_review_that_is_not_a_report_is_still_matched_by_topic(
        self, draft, isolated_config
    ):
        directory = self._review_reports()
        (directory / "figure.png").write_bytes(b"\x89PNG")

        names = {
            name for _, name in _archive.bundle_members(["dt-for-engineers"], with_rendered=True)
        }

        assert "review/dt-for-engineers/figure.png" in names

    def test_a_name_selects_one_drafts_reports(self, draft, isolated_config):
        self._review_reports()
        self._review_reports(topic="unrelated-topic")
        names = {
            name
            for _, name in _archive.bundle_members(["dt-for-engineers/survey"], with_rendered=False)
        }
        assert "review/dt-for-engineers/survey.provenance.md" in names
        assert not any("unrelated-topic" in name for name in names)

    def _figures(self, draft, *names):
        folder = draft.parent / "figures"
        folder.mkdir(parents=True, exist_ok=True)
        for name in names:
            (folder / f"{name}.tex").write_text("\\begin{tikzpicture}\\end{tikzpicture}\n")
            (folder / f"{name}.txt").write_text("[ ascii ]\n")

    def test_naming_a_draft_bundles_the_figures_it_names(self, draft):
        draft.write_text("# A survey\n\n<!-- figure: figures/flow -->\n", encoding="utf-8")
        self._figures(draft, "flow", "other")
        names = {
            name
            for _, name in _archive.bundle_members(["dt-for-engineers/survey"], with_rendered=False)
        }
        assert "drafts/dt-for-engineers/figures/flow.tex" in names
        assert "drafts/dt-for-engineers/figures/flow.txt" in names
        assert "drafts/dt-for-engineers/figures/other.tex" not in names

    def test_a_flat_draft_bundles_its_figures_from_the_shared_folder(self, isolated_config):
        config.DRAFTS_DIR.mkdir(parents=True)
        flat = config.DRAFTS_DIR / "survey.md"
        flat.write_text("# s\n\n<!-- figure: figures/flow -->\n", encoding="utf-8")
        self._figures(flat, "flow")
        names = {name for _, name in _archive.bundle_members(["survey"], with_rendered=False)}
        assert names == {
            "drafts/survey.md",
            "drafts/figures/flow.tex",
            "drafts/figures/flow.txt",
        }

    def test_a_figure_not_yet_drawn_is_left_out(self, draft):
        draft.write_text("# A survey\n\n<!-- figure: figures/later -->\n", encoding="utf-8")
        names = {
            name
            for _, name in _archive.bundle_members(["dt-for-engineers/survey"], with_rendered=False)
        }
        assert names == {"drafts/dt-for-engineers/survey.md"}

    def test_naming_a_draft_bundles_its_acceptance_record(self, draft):
        directory = self._review_reports()
        (directory / "survey.accepted.json").write_text("{}\n")
        names = {
            name
            for _, name in _archive.bundle_members(["dt-for-engineers/survey"], with_rendered=False)
        }
        assert "review/dt-for-engineers/survey.accepted.json" in names

    def test_export_refuses_a_symlinked_file_and_writes_nothing(self, draft, tmp_path):
        dossier.init(draft, "survey")
        real = tmp_path / "elsewhere.md"
        real.write_text("# kept elsewhere\n")
        link = dossier.dossier_dir(draft) / "notes.md"
        link.symlink_to(real)
        out = tmp_path / "bundle.tar.gz"
        with pytest.raises(dossier.DossierError, match="notes.md is a symlink"):
            _archive.export([], out)
        assert not out.exists()

    def test_the_symlink_refusal_names_the_link_not_its_target(self, draft, tmp_path, monkeypatch):
        monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path)
        dossier.init(draft, "survey")
        (dossier.dossier_dir(draft) / "alias.md").symlink_to("scope.md")
        with pytest.raises(dossier.DossierError) as caught:
            _archive.export([], tmp_path / "bundle.tar.gz")
        assert "survey/alias.md is a symlink" in str(caught.value)

    def test_a_named_topic_with_a_file_that_is_not_utf8_still_exports(self, draft, tmp_path):
        draft.write_text("# A survey\n\n<!-- figure: figures/flow -->\n", encoding="utf-8")
        self._figures(draft, "flow")
        (draft.parent / "figures" / "flow.tex").write_bytes("caf\xe9\n".encode("latin-1"))
        (draft.parent / "notes.md").write_bytes("na\xefve\n".encode("latin-1"))
        out, _ = _archive.export(["dt-for-engineers"], tmp_path / "bundle.tar.gz")
        with tarfile.open(out) as tar:
            names = set(tar.getnames())
        assert "drafts/dt-for-engineers/notes.md" in names
        assert "drafts/dt-for-engineers/figures/flow.tex" in names

    def test_exporting_nothing_is_an_error_rather_than_an_empty_archive(self, isolated_config):
        with pytest.raises(dossier.DossierError, match="Nothing to export"):
            _archive.export([], Path("out.tar.gz"))

    def test_writes_an_archive(self, draft, tmp_path):
        dossier.init(draft, "survey")
        out, count = _archive.export([], tmp_path / "bundle.tar.gz")
        assert out.is_file()
        assert count >= 2
        with tarfile.open(out) as tar:
            assert "drafts/dt-for-engineers/survey.md" in tar.getnames()


class TestRestore:
    @pytest.fixture
    def bundle(self, draft, tmp_path):
        dossier.init(draft, "survey")
        out, _ = _archive.export([], tmp_path / "bundle.tar.gz")
        return out

    def test_is_a_dry_run_by_default(self, bundle, draft):
        draft.unlink()
        plan = _archive.restore(bundle)
        assert not plan.performed
        assert not draft.exists()
        assert draft in plan.new

    def test_force_writes_the_files_back(self, bundle, draft):
        target = dossier.dossier_dir(draft)
        draft.unlink()
        (target / "scope.md").unlink()
        plan = _archive.restore(bundle, force=True)
        assert plan.performed
        assert draft.is_file()
        assert (target / "scope.md").is_file()

    def test_a_bundle_carrying_review_reports_round_trips(self, draft, tmp_path):
        dossier.init(draft, "survey")
        report = config.REVIEW_DIR / "dt-for-engineers" / "survey.provenance.md"
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text("# provenance\n")

        out, _ = _archive.export([], tmp_path / "bundle.tar.gz")
        report.unlink()

        plan = _archive.restore(out, force=True)

        assert plan.performed
        assert report.is_file()
        assert report.read_text() == "# provenance\n"

    def test_reports_which_files_it_would_overwrite(self, bundle, draft):
        plan = _archive.restore(bundle)
        assert draft in plan.overwrite
        assert not plan.new

    def test_round_trips_content_exactly(self, bundle, draft):
        original = draft.read_text()
        draft.write_text("# clobbered\n")
        _archive.restore(bundle, force=True)
        assert draft.read_text() == original

    def test_a_path_too_long_for_a_tar_header_round_trips(self, isolated_config, tmp_path):
        deep = config.DRAFTS_DIR / ("topic-" + "x" * 90) / ("sub-" + "y" * 90)
        deep.mkdir(parents=True)
        draft = deep / ("survey-" + "z" * 80 + ".md")
        draft.write_text("# A survey with an inconveniently long path\n")
        assert len(str(draft.relative_to(config.DRAFTS_DIR))) > 100

        dossier.init(draft, "survey")
        archive, _ = _archive.export([], tmp_path / "long.tar.gz")

        draft.unlink()
        plan = _archive.restore(archive, force=True)
        assert plan.performed
        assert draft.is_file()
        assert draft.read_text() == "# A survey with an inconveniently long path\n"
        assert (dossier.dossier_dir(draft) / "scope.md").is_file()

    def _archive_containing(self, tmp_path, name, payload=b"x"):
        archive = tmp_path / "hostile.tar.gz"
        member = tmp_path / "payload"
        member.write_bytes(payload)
        with tarfile.open(archive, "w:gz") as tar:
            tar.add(member, arcname=name)
        return archive

    @pytest.mark.parametrize("name", ["open.json", ".lock", "labels.json", "head.md"])
    def test_a_machine_only_authorship_file_is_never_unpacked(self, draft, tmp_path, name):
        dossier.init(draft, "survey")
        relative = dossier.dossier_dir(draft).relative_to(config.CONTENT_DIR)
        member = (relative / "authorship" / name).as_posix()
        archive = self._archive_containing(tmp_path, member, b'{"run": "theirs"}')
        plan = _archive.restore(archive, force=True)
        target = config.CONTENT_DIR / member
        assert plan.performed and not target.exists()
        assert target not in plan.new + plan.overwrite

    def test_refuses_a_member_that_escapes_the_content_directory(self, isolated_config, tmp_path):
        archive = self._archive_containing(tmp_path, "drafts/../../../etc/passwd")
        with pytest.raises(dossier.DossierError, match="escapes"):
            _archive.restore(archive, force=True)

    def test_refuses_an_absolute_member(self, isolated_config, tmp_path):
        archive = tmp_path / "abs.tar.gz"
        payload = tmp_path / "payload"
        payload.write_bytes(b"x")
        with tarfile.open(archive, "w:gz") as tar:
            info = tar.gettarinfo(payload, arcname="/etc/passwd")
            with payload.open("rb") as handle:
                tar.addfile(info, handle)
        with pytest.raises(dossier.DossierError, match="escapes|not under"):
            _archive.restore(archive, force=True)

    def test_refuses_a_member_outside_the_three_known_directories(self, isolated_config, tmp_path):
        archive = self._archive_containing(tmp_path, "ledger.sqlite")
        with pytest.raises(dossier.DossierError, match="not under"):
            _archive.restore(archive, force=True)

    def test_refuses_a_symlink_member(self, isolated_config, tmp_path):
        archive = tmp_path / "link.tar.gz"
        with tarfile.open(archive, "w:gz") as tar:
            info = tarfile.TarInfo("drafts/evil.md")
            info.type = tarfile.SYMTYPE
            info.linkname = "/etc/passwd"
            tar.addfile(info)
        with pytest.raises(dossier.DossierError, match="not a regular file"):
            _archive.restore(archive, force=True)

    def test_an_unsafe_member_blocks_the_whole_archive(self, isolated_config, tmp_path):
        archive = tmp_path / "mixed.tar.gz"
        good = tmp_path / "good.md"
        good.write_text("# fine\n")
        with tarfile.open(archive, "w:gz") as tar:
            tar.add(good, arcname="drafts/good.md")
            tar.add(good, arcname="../escape.md")
        with pytest.raises(dossier.DossierError):
            _archive.restore(archive, force=True)
        assert not (config.DRAFTS_DIR / "good.md").exists()


class TestRetrievalLog:
    def test_appends_a_row_and_totals_it(self, draft):
        dossier.init(draft, "survey")
        dossier.log_retrieval(draft, "search", "digital twin", 15, 15, 2400)
        dossier.log_retrieval(draft, "evidence", "digital twin", 1, 3, 2100)
        assert retrieval_cost(dossier.dossier_dir(draft)) == (2, 4500)

    def test_creates_the_file_for_a_dossier_that_predates_it(self, draft):
        dossier.init(draft, "survey")
        (dossier.dossier_dir(draft) / "retrieval.md").unlink()
        dossier.log_retrieval(draft, "search", "q", 15, 15, 100)
        assert retrieval_cost(dossier.dossier_dir(draft)) == (1, 100)

    def test_creates_the_dossier_when_a_skill_logs_before_init(self, draft):
        dossier.log_retrieval(draft, "search", "q", 15, 15, 100)
        assert (dossier.dossier_dir(draft) / "retrieval.md").is_file()

    def test_logging_before_init_leaves_init_free_to_write_the_rest(self, draft):
        dossier.log_retrieval(draft, "search", "q", 15, 15, 100)
        written = {path.name for path in dossier.init(draft, "survey")}
        assert "retrieval.md" not in written
        assert "scope.md" in written
        assert retrieval_cost(dossier.dossier_dir(draft)) == (1, 100)

    def test_a_pipe_in_the_query_does_not_break_the_row(self, draft):
        dossier.init(draft, "survey")
        dossier.log_retrieval(draft, "search", "twin | shadow", 15, 15, 100)
        assert retrieval_cost(dossier.dossier_dir(draft)) == (1, 100)

    def test_a_hand_edited_row_is_skipped_rather_than_fatal(self, draft):
        dossier.init(draft, "survey")
        dossier.log_retrieval(draft, "search", "q", 15, 15, 100)
        path = dossier.dossier_dir(draft) / "retrieval.md"
        path.write_text(path.read_text() + "| 2026-08-06 | search | q | 15 | 15 | lots |\n")
        assert retrieval_cost(dossier.dossier_dir(draft)) == (1, 100)

    def test_no_log_means_no_cost(self, draft):
        dossier.init(draft, "survey")
        assert retrieval_cost(dossier.dossier_dir(draft)) == (0, 0)

    def test_a_stale_existence_check_cannot_truncate_another_writers_row(self, draft, monkeypatch):
        dossier.init(draft, "survey")
        (dossier.dossier_dir(draft) / "retrieval.md").unlink()
        dossier.log_retrieval(draft, "search", "first", 15, 15, 100)

        # A nested context, not monkeypatch.undo(): undo() would also revert
        # isolated_config's patches.
        with monkeypatch.context() as stale:
            stale.setattr(Path, "exists", lambda self: False)
            dossier.log_retrieval(draft, "search", "second", 15, 15, 200)

        assert retrieval_cost(dossier.dossier_dir(draft)) == (2, 300)

    def test_a_row_appended_while_the_file_is_being_created_is_not_overwritten(
        self, draft, monkeypatch
    ):
        dossier.init(draft, "survey")
        path = dossier.dossier_dir(draft) / "retrieval.md"
        path.unlink()

        real_open, injected = Path.open, []

        def racing_open(self, mode="r", *args, **kwargs):
            handle = real_open(self, mode, *args, **kwargs)
            if self.name == "retrieval.md" and "r" not in mode and not injected:
                injected.append(True)
                with real_open(self, "a", encoding="utf-8") as other:
                    other.write("| 2026-08-08 | search | loser | 15 | 15 | 200 |\n")
            return handle

        with monkeypatch.context() as racing:
            racing.setattr(Path, "open", racing_open)
            dossier.log_retrieval(draft, "search", "winner", 15, 15, 100)

        assert injected, "the interleaving never happened, so nothing was tested"
        assert retrieval_cost(dossier.dossier_dir(draft)) == (2, 300)

    def test_a_newline_in_the_query_does_not_split_the_row(self, draft):
        dossier.init(draft, "survey")
        dossier.log_retrieval(draft, "search", "digital twin\narchitecture", 15, 15, 100)
        text = (dossier.dossier_dir(draft) / "retrieval.md").read_text()
        assert "digital twin architecture" in text
        assert retrieval_cost(dossier.dossier_dir(draft)) == (1, 100)

    def test_tabs_and_carriage_returns_are_flattened_too(self, draft):
        dossier.init(draft, "survey")
        dossier.log_retrieval(draft, "search", "twin\tshadow\r\nmodel", 15, 15, 100)
        assert retrieval_cost(dossier.dossier_dir(draft)) == (1, 100)

    def test_a_scoped_call_records_its_collection(self, draft):
        dossier.init(draft, "survey")
        dossier.log_retrieval(draft, "search", "q", 15, 15, 100, collection="Digital twins")
        text = (dossier.dossier_dir(draft) / "retrieval.md").read_text()
        assert "| Digital twins |" in text

    def test_a_call_records_the_section_it_was_run_for(self, draft):
        dossier.init(draft, "survey")
        dossier.log_retrieval(draft, "search", "staleness budget", 5, 5, 100, section="Background")
        row = (dossier.dossier_dir(draft) / "retrieval.md").read_text().splitlines()[-1]
        assert row.endswith("| Background |")
        assert len(row.strip().strip("|").split(" | ")) == 12

    def test_a_declared_query_takes_its_outline_section(self, draft):
        dossier.init(draft, "survey")
        (dossier.dossier_dir(draft) / "outline.md").write_text(
            "# Outline\n## Keeping the twin true\nqueries:\n- staleness budget\n"
        )
        dossier.log_retrieval(draft, "search", "staleness budget", 5, 5, 100)
        text = (dossier.dossier_dir(draft) / "retrieval.md").read_text()
        assert text.splitlines()[-1].endswith("| Keeping the twin true |")
        assert _retrieval.recorded_queries_with_section(dossier.dossier_dir(draft)) == {
            "staleness budget": "Keeping the twin true"
        }

    def test_a_pipe_in_a_section_is_escaped(self, draft):
        dossier.init(draft, "survey")
        dossier.log_retrieval(draft, "search", "q", 5, 5, 100, section="A | B")
        assert _retrieval.recorded_queries_with_section(dossier.dossier_dir(draft)) == {
            "q": "A | B"
        }

    def test_the_last_non_empty_section_wins_and_old_rows_have_none(self, draft):
        dossier.init(draft, "survey")
        path = dossier.dossier_dir(draft) / "retrieval.md"
        path.write_text(path.read_text() + "| 2026-01-01 | search | old | 15 | 15 | 100 |\n")
        dossier.log_retrieval(draft, "search", "q", 5, 5, 100, section="One")
        dossier.log_retrieval(draft, "search", "q", 5, 5, 100, section="Two")
        dossier.log_retrieval(draft, "search", "q", 5, 5, 100)
        assert _retrieval.recorded_queries_with_section(dossier.dossier_dir(draft)) == {"q": "Two"}

    def test_a_ten_cell_row_is_still_refused(self, draft):
        dossier.init(draft, "survey")
        path = dossier.dossier_dir(draft) / "retrieval.md"
        path.write_text(path.read_text() + "| 2026-01-01 | search | q | 1 | 1 | 9 | | | | 1.2 |\n")
        assert retrieval_cost(dossier.dossier_dir(draft)) == (0, 0)

    def test_a_row_written_before_the_collection_column_still_parses(self, draft):
        dossier.init(draft, "survey")
        path = dossier.dossier_dir(draft) / "retrieval.md"
        path.write_text(path.read_text() + "| 2026-01-01 | search | q | 15 | 15 | 100 |\n")
        assert retrieval_cost(dossier.dossier_dir(draft)) == (1, 100)

    def test_the_bm25_settings_in_force_are_recorded(self, draft, monkeypatch):
        dossier.init(draft, "survey")
        monkeypatch.setattr(config, "RETRIEVAL_K1", 8.0)
        monkeypatch.setattr(config, "RETRIEVAL_B", 0.5)
        dossier.log_retrieval(draft, "search", "q", 15, 15, 100)
        text = (dossier.dossier_dir(draft) / "retrieval.md").read_text()
        assert "| 8.0 | 0.5 |" in text

    def test_the_shipped_defaults_are_recorded_rather_than_left_blank(self, draft, monkeypatch):
        dossier.init(draft, "survey")
        monkeypatch.setattr(config, "RETRIEVAL_K1", 1.5)
        monkeypatch.setattr(config, "RETRIEVAL_B", 0.75)
        dossier.log_retrieval(draft, "search", "q", 15, 15, 100)
        text = (dossier.dossier_dir(draft) / "retrieval.md").read_text()
        assert "| 1.5 | 0.75 |" in text

    def test_a_row_written_before_the_bm25_columns_still_parses(self, draft):
        dossier.init(draft, "survey")
        path = dossier.dossier_dir(draft) / "retrieval.md"
        path.write_text(
            path.read_text() + "| 2026-01-01 | search | q | 15 | 15 | 100 |  | declared |\n"
        )
        assert retrieval_cost(dossier.dossier_dir(draft)) == (1, 100)

    def test_the_bm25_columns_do_not_disturb_the_older_ones(self, draft, monkeypatch):
        dossier.init(draft, "survey")
        monkeypatch.setattr(config, "RETRIEVAL_K1", 3.0)
        monkeypatch.setattr(config, "RETRIEVAL_B", 0.6)
        dossier.log_retrieval(
            draft, "search", "q", 15, 15, 100, collection="Digital twins", origin="declared"
        )
        pairs = _retrieval.recorded_queries_with_collection(dossier.dossier_dir(draft))
        assert pairs == [("q", "Digital twins")]
        assert _retrieval.recorded_queries_with_origin(dossier.dossier_dir(draft)) == [
            ("q", "declared")
        ]


class TestRevisionMarker:
    def test_calls_before_any_marker_are_the_initial_draft_segment(self, draft):
        dossier.init(draft, "survey")
        dossier.log_retrieval(draft, "search", "q", 15, 15, 100)
        segments = _retrieval.retrieval_cost_by_revision(dossier.dossier_dir(draft))
        assert segments == [_retrieval.RevisionCost("initial draft", 1, 100)]

    def test_a_marker_starts_a_new_segment(self, draft):
        dossier.init(draft, "survey")
        dossier.log_retrieval(draft, "search", "q1", 15, 15, 100)
        _retrieval.mark_revision(draft, "shorten intro")
        dossier.log_retrieval(draft, "search", "q2", 15, 15, 200)
        segments = _retrieval.retrieval_cost_by_revision(dossier.dossier_dir(draft))
        assert segments == [
            _retrieval.RevisionCost("initial draft", 1, 100),
            _retrieval.RevisionCost("shorten intro", 1, 200),
        ]

    def test_same_day_revisions_are_kept_separate(self, draft):
        dossier.init(draft, "survey")
        _retrieval.mark_revision(draft, "morning pass")
        dossier.log_retrieval(draft, "search", "q1", 15, 15, 100)
        _retrieval.mark_revision(draft, "afternoon pass")
        dossier.log_retrieval(draft, "search", "q2", 15, 15, 200)
        segments = _retrieval.retrieval_cost_by_revision(dossier.dossier_dir(draft))
        assert [s.label for s in segments] == ["morning pass", "afternoon pass"]
        assert [s.chars for s in segments] == [100, 200]

    def test_an_unlabelled_marker_is_numbered_by_order(self, draft):
        dossier.init(draft, "survey")
        _retrieval.mark_revision(draft)
        dossier.log_retrieval(draft, "search", "q1", 15, 15, 100)
        _retrieval.mark_revision(draft)
        dossier.log_retrieval(draft, "search", "q2", 15, 15, 200)
        segments = _retrieval.retrieval_cost_by_revision(dossier.dossier_dir(draft))
        assert [s.label for s in segments] == ["revision 1", "revision 2"]

    def test_a_revision_that_logged_nothing_is_dropped_not_zeroed(self, draft):
        dossier.init(draft, "survey")
        dossier.log_retrieval(draft, "search", "q1", 15, 15, 100)
        _retrieval.mark_revision(draft, "no search needed")
        _retrieval.mark_revision(draft, "this one searched")
        dossier.log_retrieval(draft, "search", "q2", 15, 15, 200)
        segments = _retrieval.retrieval_cost_by_revision(dossier.dossier_dir(draft))
        assert [s.label for s in segments] == ["initial draft", "this one searched"]

    def test_marker_numbering_stays_stable_across_a_dropped_revision(self, draft):
        dossier.init(draft, "survey")
        _retrieval.mark_revision(draft)
        dossier.log_retrieval(draft, "search", "q1", 15, 15, 100)
        _retrieval.mark_revision(draft)  # logged nothing, dropped below
        _retrieval.mark_revision(draft)
        dossier.log_retrieval(draft, "search", "q2", 15, 15, 200)
        segments = _retrieval.retrieval_cost_by_revision(dossier.dossier_dir(draft))
        assert [s.label for s in segments] == ["revision 1", "revision 3"]

    def test_no_markers_at_all_is_one_initial_draft_segment(self, draft):
        dossier.init(draft, "survey")
        dossier.log_retrieval(draft, "search", "q", 15, 15, 100)
        dossier.log_retrieval(draft, "evidence", "q", 1, 3, 50)
        segments = _retrieval.retrieval_cost_by_revision(dossier.dossier_dir(draft))
        assert segments == [_retrieval.RevisionCost("initial draft", 2, 150)]

    def test_a_trailing_marker_with_nothing_after_it_is_dropped(self, draft):
        dossier.init(draft, "survey")
        dossier.log_retrieval(draft, "search", "q", 15, 15, 100)
        _retrieval.mark_revision(draft, "just started")
        segments = _retrieval.retrieval_cost_by_revision(dossier.dossier_dir(draft))
        assert [s.label for s in segments] == ["initial draft"]

    def test_marker_rows_are_excluded_from_retrieval_cost(self, draft):
        dossier.init(draft, "survey")
        dossier.log_retrieval(draft, "search", "q", 15, 15, 100)
        _retrieval.mark_revision(draft, "pass two")
        assert retrieval_cost(dossier.dossier_dir(draft)) == (1, 100)

    def test_creates_the_dossier_when_called_before_init(self, draft):
        _retrieval.mark_revision(draft, "early")
        assert (dossier.dossier_dir(draft) / "retrieval.md").is_file()

    def test_a_pipe_in_the_label_does_not_break_the_row(self, draft):
        dossier.init(draft, "survey")
        _retrieval.mark_revision(draft, "shorten | tighten")
        dossier.log_retrieval(draft, "search", "q", 15, 15, 100)
        segments = _retrieval.retrieval_cost_by_revision(dossier.dossier_dir(draft))
        assert len(segments) == 1
        assert segments[0].label == "shorten | tighten"

    def test_status_lifetime_totals_match_retrieval_cost(self, draft):
        dossier.init(draft, "survey")
        dossier.log_retrieval(draft, "search", "q1", 15, 15, 100)
        _retrieval.mark_revision(draft, "shorten intro")
        dossier.log_retrieval(draft, "search", "q2", 15, 15, 200)
        _retrieval.mark_revision(draft, "no search needed")  # empty, dropped

        report = _status.status(draft)
        calls, chars = retrieval_cost(dossier.dossier_dir(draft))
        assert (report.retrieval_calls, report.retrieval_chars) == (calls, chars) == (2, 300)


class TestRecordedQueries:
    def test_reads_the_queries_out_of_retrieval_md(self, draft):
        dossier.init(draft, "survey")
        dossier.log_retrieval(draft, "search", "digital twin", 15, 15, 100)
        dossier.log_retrieval(draft, "evidence", "co-simulation", 2, 2, 100)
        assert _retrieval.recorded_queries(dossier.dossier_dir(draft)) == [
            "digital twin",
            "co-simulation",
        ]

    def test_a_repeated_query_is_reported_once_in_first_seen_order(self, draft):
        dossier.init(draft, "survey")
        for query in ("twin", "shadow", "twin"):
            dossier.log_retrieval(draft, "search", query, 5, 5, 100)
        assert _retrieval.recorded_queries(dossier.dossier_dir(draft)) == ["twin", "shadow"]

    def test_an_escaped_pipe_is_restored(self, draft):
        dossier.init(draft, "survey")
        dossier.log_retrieval(draft, "search", "twin | shadow", 5, 5, 100)
        assert _retrieval.recorded_queries(dossier.dossier_dir(draft)) == ["twin | shadow"]

    def test_a_hand_edited_row_that_does_not_parse_is_skipped(self, draft):
        dossier.init(draft, "survey")
        path = dossier.dossier_dir(draft) / "retrieval.md"
        with path.open("a", encoding="utf-8") as handle:
            handle.write("| 2026-01-01 | search | only three cells |\n")
        dossier.log_retrieval(draft, "search", "real query", 5, 5, 100)
        assert _retrieval.recorded_queries(dossier.dossier_dir(draft)) == ["real query"]

    def test_an_empty_query_cell_is_not_a_query(self, draft):
        dossier.init(draft, "survey")
        path = dossier.dossier_dir(draft) / "retrieval.md"
        with path.open("a", encoding="utf-8") as handle:
            handle.write("| 2026-01-01 | search |  | 5 | 5 | 100 |\n")
        assert _retrieval.recorded_queries(dossier.dossier_dir(draft)) == []

    def test_no_retrieval_file_means_no_queries(self, draft):
        dossier.init(draft, "survey")
        (dossier.dossier_dir(draft) / "retrieval.md").unlink()
        assert _retrieval.recorded_queries(dossier.dossier_dir(draft)) == []

    def test_a_revision_label_is_never_reported_as_a_query(self, draft):
        dossier.init(draft, "survey")
        dossier.log_retrieval(draft, "search", "digital twin", 15, 15, 100)
        _retrieval.mark_revision(draft, "shorten the introduction")
        dossier.log_retrieval(draft, "search", "co-simulation", 2, 2, 100)
        assert _retrieval.recorded_queries(dossier.dossier_dir(draft)) == [
            "digital twin",
            "co-simulation",
        ]

    def test_an_unlabelled_revision_marker_contributes_no_empty_query(self, draft):
        dossier.init(draft, "survey")
        _retrieval.mark_revision(draft)
        dossier.log_retrieval(draft, "search", "digital twin", 15, 15, 100)
        assert _retrieval.recorded_queries(dossier.dossier_dir(draft)) == ["digital twin"]


class TestRecordedQueriesWithCollection:
    def test_an_unscoped_call_pairs_with_an_empty_collection(self, draft):
        dossier.init(draft, "survey")
        dossier.log_retrieval(draft, "search", "digital twin", 15, 15, 100)
        assert _retrieval.recorded_queries_with_collection(dossier.dossier_dir(draft)) == [
            ("digital twin", ""),
        ]

    def test_a_scoped_call_pairs_with_its_collection(self, draft):
        dossier.init(draft, "survey")
        dossier.log_retrieval(
            draft, "search", "digital twin", 15, 15, 100, collection="Digital twins"
        )
        assert _retrieval.recorded_queries_with_collection(dossier.dossier_dir(draft)) == [
            ("digital twin", "Digital twins"),
        ]

    def test_the_same_query_scoped_and_unscoped_are_two_distinct_pairs(self, draft):
        dossier.init(draft, "survey")
        dossier.log_retrieval(draft, "search", "twin", 15, 15, 100)
        dossier.log_retrieval(draft, "search", "twin", 15, 15, 100, collection="Digital twins")
        assert _retrieval.recorded_queries_with_collection(dossier.dossier_dir(draft)) == [
            ("twin", ""),
            ("twin", "Digital twins"),
        ]

    def test_a_repeated_scoped_pair_is_reported_once(self, draft):
        dossier.init(draft, "survey")
        for _ in range(2):
            dossier.log_retrieval(draft, "search", "twin", 15, 15, 100, collection="Digital twins")
        assert _retrieval.recorded_queries_with_collection(dossier.dossier_dir(draft)) == [
            ("twin", "Digital twins"),
        ]

    def test_a_row_written_before_the_collection_column_pairs_with_empty(self, draft):
        dossier.init(draft, "survey")
        path = dossier.dossier_dir(draft) / "retrieval.md"
        path.write_text(path.read_text() + "| 2026-01-01 | search | old query | 15 | 15 | 100 |\n")
        assert _retrieval.recorded_queries_with_collection(dossier.dossier_dir(draft)) == [
            ("old query", ""),
        ]

    def test_a_revision_marker_contributes_no_pair(self, draft):
        dossier.init(draft, "survey")
        dossier.log_retrieval(draft, "search", "digital twin", 15, 15, 100)
        _retrieval.mark_revision(draft, "shorten the introduction")
        dossier.log_retrieval(draft, "search", "co-simulation", 2, 2, 100)
        assert _retrieval.recorded_queries_with_collection(dossier.dossier_dir(draft)) == [
            ("digital twin", ""),
            ("co-simulation", ""),
        ]

    def test_no_retrieval_file_means_no_pairs(self, draft):
        dossier.init(draft, "survey")
        (dossier.dossier_dir(draft) / "retrieval.md").unlink()
        assert _retrieval.recorded_queries_with_collection(dossier.dossier_dir(draft)) == []

    def test_an_empty_query_cell_contributes_no_pair(self, draft):
        dossier.init(draft, "survey")
        path = dossier.dossier_dir(draft) / "retrieval.md"
        with path.open("a", encoding="utf-8") as handle:
            handle.write("| 2026-01-01 | search |  | 5 | 5 | 100 | Digital twins |\n")
        assert _retrieval.recorded_queries_with_collection(dossier.dossier_dir(draft)) == []


class TestRecordedQueriesWithEvidence:
    def test_a_call_that_returned_rows_reports_evidence(self, draft):
        dossier.init(draft, "survey")
        dossier.log_retrieval(draft, "search", "digital twin", 15, 15, 100, origin="declared")
        assert _retrieval.recorded_queries_with_evidence(dossier.dossier_dir(draft)) == [
            ("digital twin", "declared", True),
        ]

    def test_a_call_that_returned_nothing_reports_no_evidence(self, draft):
        dossier.init(draft, "survey")
        dossier.log_retrieval(draft, "search", "digital twin", 15, 0, 0, origin="declared")
        assert _retrieval.recorded_queries_with_evidence(dossier.dossier_dir(draft)) == [
            ("digital twin", "declared", False),
        ]

    def test_rows_are_folded_together_before_the_pair_is_deduplicated(self, draft):
        dossier.init(draft, "survey")
        dossier.log_retrieval(draft, "search", "digital twin", 15, 0, 0, origin="declared")
        dossier.log_retrieval(draft, "search", "digital twin", 15, 4, 900, origin="declared")
        assert _retrieval.recorded_queries_with_evidence(dossier.dossier_dir(draft)) == [
            ("digital twin", "declared", True),
        ]

    def test_the_empty_call_may_be_the_later_one(self, draft):
        dossier.init(draft, "survey")
        dossier.log_retrieval(draft, "search", "digital twin", 15, 4, 900, origin="declared")
        dossier.log_retrieval(draft, "search", "digital twin", 15, 0, 0, origin="declared")
        assert _retrieval.recorded_queries_with_evidence(dossier.dossier_dir(draft)) == [
            ("digital twin", "declared", True),
        ]

    def test_the_same_query_at_two_origins_is_two_distinct_answers(self, draft):
        dossier.init(draft, "survey")
        dossier.log_retrieval(draft, "search", "twin", 15, 0, 0, origin="declared")
        dossier.log_retrieval(draft, "search", "twin", 15, 6, 400, origin="extended")
        assert _retrieval.recorded_queries_with_evidence(dossier.dossier_dir(draft)) == [
            ("twin", "declared", False),
            ("twin", "extended", True),
        ]

    def test_an_unreadable_results_cell_is_not_read_as_empty(self, draft):
        dossier.init(draft, "survey")
        path = dossier.dossier_dir(draft) / "retrieval.md"
        row = "| 2026-01-01 | search | hand edited | 15 | some | 100 | | declared |\n"
        path.write_text(path.read_text() + row)
        assert _retrieval.recorded_queries_with_evidence(dossier.dossier_dir(draft)) == [
            ("hand edited", "declared", True),
        ]

    def test_a_revision_marker_is_not_a_call(self, draft):
        dossier.init(draft, "survey")
        _retrieval.mark_revision(draft, "shorten intro")
        assert _retrieval.recorded_queries_with_evidence(dossier.dossier_dir(draft)) == []


class TestTheExpandedColumn:
    def test_the_expansion_is_written_as_the_ninth_cell(self, draft):
        dossier.init(draft, "survey")
        path = dossier.log_retrieval(
            draft, "search", "DT fidelity", 5, 5, 100, expanded="dt -> digital twin"
        )
        row = path.read_text().splitlines()[-1]
        assert [c.strip() for c in row.strip().strip("|").split("|")][8] == "dt -> digital twin"
        assert row.count("|") == 13

    def test_a_call_that_expanded_nothing_writes_an_empty_cell(self, draft):
        dossier.init(draft, "survey")
        path = dossier.log_retrieval(draft, "search", "digital twin", 5, 5, 100)
        assert path.read_text().splitlines()[-1].endswith("| 100 |  |  |  | 1.5 | 0.75 |  |")

    def test_a_pipe_in_an_expansion_cannot_split_the_row(self, draft):
        dossier.init(draft, "survey")
        dossier.log_retrieval(draft, "search", "q", 5, 5, 100, expanded="dt -> a | b")
        assert _retrieval.recorded_queries(dossier.dossier_dir(draft)) == ["q"]

    def test_a_row_with_an_expansion_still_costs_what_it_cost(self, draft):
        dossier.init(draft, "survey")
        dossier.log_retrieval(draft, "search", "q", 5, 5, 700, expanded="dt -> digital twin")
        segments = _retrieval.retrieval_cost_by_revision(dossier.dossier_dir(draft))
        assert [(s.calls, s.chars) for s in segments] == [(1, 700)]

    def test_a_row_written_before_this_column_still_parses(self, draft):
        dossier.init(draft, "survey")
        path = dossier.dossier_dir(draft) / "retrieval.md"
        row = "| 2026-01-01 | search | old query | 15 | 15 | 100 | | declared |\n"
        path.write_text(path.read_text() + row)
        assert _retrieval.recorded_queries_with_origin(dossier.dossier_dir(draft)) == [
            ("old query", "declared"),
        ]


class TestRecordedQueriesWithOrigin:
    def test_a_declared_call_pairs_with_declared(self, draft):
        dossier.init(draft, "survey")
        dossier.log_retrieval(draft, "search", "digital twin", 15, 15, 100, origin="declared")
        assert _retrieval.recorded_queries_with_origin(dossier.dossier_dir(draft)) == [
            ("digital twin", "declared"),
        ]

    def test_an_extended_call_pairs_with_extended(self, draft):
        dossier.init(draft, "survey")
        dossier.log_retrieval(draft, "search", "digital twin", 15, 15, 100, origin="extended")
        assert _retrieval.recorded_queries_with_origin(dossier.dossier_dir(draft)) == [
            ("digital twin", "extended"),
        ]

    def test_a_call_with_no_origin_pairs_with_empty(self, draft):
        dossier.init(draft, "survey")
        dossier.log_retrieval(draft, "search", "digital twin", 15, 15, 100)
        assert _retrieval.recorded_queries_with_origin(dossier.dossier_dir(draft)) == [
            ("digital twin", ""),
        ]

    def test_a_row_written_before_the_origin_column_pairs_with_empty(self, draft):
        dossier.init(draft, "survey")
        path = dossier.dossier_dir(draft) / "retrieval.md"
        row = "| 2026-01-01 | search | old query | 15 | 15 | 100 | |\n"
        path.write_text(path.read_text() + row)
        assert _retrieval.recorded_queries_with_origin(dossier.dossier_dir(draft)) == [
            ("old query", ""),
        ]

    def test_a_row_written_before_the_collection_column_pairs_with_empty_origin_too(self, draft):
        dossier.init(draft, "survey")
        path = dossier.dossier_dir(draft) / "retrieval.md"
        row = "| 2026-01-01 | search | ancient query | 15 | 15 | 100 |\n"
        path.write_text(path.read_text() + row)
        assert _retrieval.recorded_queries_with_origin(dossier.dossier_dir(draft)) == [
            ("ancient query", ""),
        ]

    def test_the_same_query_declared_and_extended_are_two_distinct_pairs(self, draft):
        dossier.init(draft, "survey")
        dossier.log_retrieval(draft, "search", "twin", 15, 15, 100, origin="declared")
        dossier.log_retrieval(draft, "search", "twin", 15, 15, 100, origin="extended")
        assert _retrieval.recorded_queries_with_origin(dossier.dossier_dir(draft)) == [
            ("twin", "declared"),
            ("twin", "extended"),
        ]

    def test_a_revision_marker_contributes_no_pair(self, draft):
        dossier.init(draft, "survey")
        dossier.log_retrieval(draft, "search", "digital twin", 15, 15, 100, origin="declared")
        _retrieval.mark_revision(draft, "shorten the introduction")
        dossier.log_retrieval(draft, "search", "co-simulation", 2, 2, 100, origin="extended")
        assert _retrieval.recorded_queries_with_origin(dossier.dossier_dir(draft)) == [
            ("digital twin", "declared"),
            ("co-simulation", "extended"),
        ]

    def test_the_landmine_also_costs_correctly_not_only_undercounts_queries(self, draft):
        dossier.init(draft, "survey")
        dossier.log_retrieval(draft, "search", "digital twin", 15, 15, 2400, origin="declared")
        assert retrieval_cost(dossier.dossier_dir(draft)) == (1, 2400)

    def test_a_row_with_an_empty_query_contributes_no_pair(self, draft):
        dossier.init(draft, "survey")
        path = dossier.dossier_dir(draft) / "retrieval.md"
        row = "| 2026-01-01 | search |  | 15 | 15 | 100 | | declared |\n"
        path.write_text(path.read_text() + row)
        assert _retrieval.recorded_queries_with_origin(dossier.dossier_dir(draft)) == []


class TestSectionCitekeys:
    def test_maps_a_citekey_to_the_sections_citing_it(self, grounded):
        (grounded / "sections.md").write_text(
            "# Sections and their citekeys\n\n| section | citekeys |\n|---|---|\n"
            "| 1. First | `a_one_2024`, `b_two_2024` |\n"
            "| 2. Second | `b_two_2024` |\n"
        )
        assert _citekeys.section_citekeys(grounded) == {
            "a_one_2024": ["1. First"],
            "b_two_2024": ["1. First", "2. Second"],
        }

    def test_a_missing_sections_file_maps_nothing(self, draft):
        assert _citekeys.section_citekeys(dossier.dossier_dir(draft)) == {}

    def test_a_row_with_no_citekeys_contributes_nothing(self, grounded):
        (grounded / "sections.md").write_text(
            "# Sections\n\n| section | citekeys |\n|---|---|\n| 1. First | none yet |\n"
        )
        assert _citekeys.section_citekeys(grounded) == {}

    def test_the_at_form_a_draft_uses_is_read_too(self, grounded):
        (grounded / "sections.md").write_text(
            "# Sections and their citekeys\n\n| section | citekeys |\n|---|---|\n"
            "| 1. First | @a_one_2024, @b_two_2024 |\n"
            "| 2. Second | `b_two_2024` |\n"
        )
        assert _citekeys.section_citekeys(grounded) == {
            "a_one_2024": ["1. First"],
            "b_two_2024": ["1. First", "2. Second"],
        }

    def test_an_at_word_with_no_separator_is_not_a_citekey(self, grounded):
        (grounded / "sections.md").write_text(
            "# Sections\n\n| section | citekeys |\n|---|---|\n| 1. First | ask @someone, see @2 |\n"
        )
        assert _citekeys.section_citekeys(grounded) == {}


class TestDrift:
    def test_a_cited_key_that_left_the_ledger_is_reported_with_its_sections(self, grounded):
        _seed_corpus([("other_paper_2025", "Other", "unrelated text")])
        report = _drift.drift(grounded)
        assert report.missing == {"kept_paper_2024": ["1. First"]}

    def test_a_rejected_key_leaving_the_ledger_is_not_a_finding(self, grounded):
        _seed_corpus([("kept_paper_2024", "Kept", "text")])
        report = _drift.drift(grounded)
        assert report.missing == {}

    def test_a_new_paper_matching_a_recorded_query_is_a_candidate(self, grounded):
        _seed_corpus(
            [
                ("kept_paper_2024", "Kept", "digital twin architecture"),
                ("fresh_twin_2026", "A fresh twin paper", "digital twin co-simulation study"),
                ("unrelated_2026", "Baking bread", "sourdough starter hydration"),
            ]
        )
        report = _drift.drift(grounded)
        assert [c.citekey for c in report.candidates] == ["fresh_twin_2026"]
        assert report.candidates[0].queries == ["digital twin"]

    def test_a_recorded_question_form_query_finds_what_search_would(self, draft):
        dossier.init(draft, "survey")
        target = dossier.dossier_dir(draft)
        (target / "evidence.md").write_text(
            "# Kept evidence\n\n## `kept_paper_2024`\n\nWhy kept.\n"
        )
        (target / "sections.md").write_text(
            "# Sections and their citekeys\n\n| section | citekeys |\n|---|---|\n"
            "| 1. First | `kept_paper_2024` |\n"
        )
        dossier.log_retrieval(draft, "search", "what is digital twin", 15, 15, 2400)
        _seed_corpus(
            [
                ("kept_paper_2024", "Kept", "digital twin architecture"),
                ("fresh_twin_2026", "A fresh twin paper", "digital twin co-simulation study"),
                ("what_only_2026", "Unrelated", "what what what happened next in the story"),
            ]
        )
        report = _drift.drift(target)
        assert [c.citekey for c in report.candidates] == ["fresh_twin_2026"]

    def test_a_paper_already_rejected_is_never_offered_again(self, grounded):
        _seed_corpus(
            [
                ("kept_paper_2024", "Kept", "digital twin"),
                ("turned_down_2023", "Turned down", "digital twin everywhere"),
            ]
        )
        report = _drift.drift(grounded)
        assert [c.citekey for c in report.candidates] == []

    def test_the_candidate_carries_why_it_was_reachable(self, grounded):
        _seed_corpus(
            [
                ("kept_paper_2024", "Kept", "digital twin"),
                ("fresh_twin_2026", "Fresh", "digital twin"),
            ]
        )
        report = _drift.drift(grounded)
        assert report.candidates[0].title == "Fresh"

    def test_no_ledger_reports_unavailable_rather_than_raising(self, grounded):
        report = _drift.drift(grounded)
        assert report.corpus_available is False
        assert report.missing == {}
        assert report.candidates == []

    def test_no_recorded_fingerprint_still_reports_missing_citations(self, grounded):
        (grounded / "scope.md").write_text("# Scope\n\n- genre: survey\n")
        _seed_corpus([("other_paper_2025", "Other", "text")])
        report = _drift.drift(grounded)
        assert report.recorded is None
        assert report.missing == {"kept_paper_2024": ["1. First"]}

    def test_an_empty_dossier_directory_is_reported_not_refused(self, draft):
        target = dossier.dossier_dir(draft)
        target.mkdir(parents=True)
        _seed_corpus([("any_paper_2025", "Any", "text")])
        report = _drift.drift(target)
        assert report.missing == {}
        assert report.candidates == []

    def test_a_dossier_whose_draft_is_gone_is_still_reported(self, grounded, draft):
        draft.unlink()
        _seed_corpus([("kept_paper_2024", "Kept", "text")])
        report = _drift.drift(grounded)
        assert report.draft is None


class TestSeparatorFreeCitekeys:
    @pytest.fixture
    def separator_free(self, draft):
        dossier.init(draft, "survey")
        target = dossier.dossier_dir(draft)
        (target / "evidence.md").write_text("# Kept evidence\n\n## `Doe2024`\n\nWhy kept.\n")
        (target / "sections.md").write_text(
            "# Sections and their citekeys\n\n| section | citekeys |\n|---|---|\n"
            "| 1. First | `Doe2024` |\n"
        )
        return target

    def test_a_separator_free_cited_key_that_left_the_ledger_is_reported(self, separator_free):
        _seed_corpus([("other_paper_2025", "Other", "unrelated text")])
        report = _drift.drift(separator_free)
        assert report.missing == {"Doe2024": ["1. First"]}

    def test_a_separator_free_key_still_in_the_ledger_is_not_missing(self, separator_free):
        _seed_corpus([("Doe2024", "Doe", "text")])
        report = _drift.drift(separator_free)
        assert report.missing == {}

    def test_a_separator_free_key_in_the_ledger_counts_as_considered(self, separator_free):
        _seed_corpus([("Doe2024", "Doe", "text")])
        assert _drift.drift(separator_free).unconsidered == 0

    def test_a_prose_word_that_is_not_in_the_ledger_is_still_not_a_citekey(self, separator_free):
        target = separator_free
        (target / "evidence.md").write_text(
            "# Kept evidence\n\n## `Doe2024`\n\nAs @someone put it.\n"
        )
        _seed_corpus([("other_paper_2025", "Other", "unrelated text")])
        assert set(_drift.drift(target).missing) == {"Doe2024"}


def _seed_unparsed(citekey, status="no_pdf"):
    from chitragupta.core.corpus import ledger

    con = ledger.connect()
    try:
        con.execute(
            "INSERT INTO items (citekey, status, last_synced) VALUES (?, ?, '2026-01-01')",
            (citekey, status),
        )
        con.commit()
    finally:
        con.close()


class TestTheCorpusIsParsedRows:
    def test_the_corpus_fingerprint_counts_only_parsed_rows(self, isolated_config):
        _seed_ledger(["a_paper_2024", "b_paper_2024"])
        _seed_unparsed("web_page_2024")
        assert dossier.known_citekeys() == {"a_paper_2024", "b_paper_2024"}

    def test_a_cited_key_whose_row_stopped_being_parsed_is_missing(self, grounded):
        _seed_corpus([("other_paper_2025", "Other", "unrelated text")])
        _seed_unparsed("kept_paper_2024")
        assert _drift.drift(grounded).missing == {"kept_paper_2024": ["1. First"]}


class TestOnlyADeclaredKeyCanGoMissing:
    def test_a_backticked_word_in_the_evidence_preamble_is_not_missing(self, draft):
        dossier.init(draft, "tutorial")
        target = dossier.dossier_dir(draft)
        (target / "evidence.md").write_text(
            "# Evidence\n\nKept by the `tutorial-writer` skill; one block per cited source.\n"
        )
        _seed_corpus([("other_paper_2025", "Other", "unrelated text")])
        assert _drift.drift(target).missing == {}

    def test_a_declared_key_that_left_the_ledger_is_still_missing(self, grounded):
        _seed_corpus([("other_paper_2025", "Other", "unrelated text")])
        assert _drift.drift(grounded).missing == {"kept_paper_2024": ["1. First"]}

    def test_a_sections_md_key_that_left_the_ledger_is_missing(self, draft):
        dossier.init(draft, "survey")
        target = dossier.dossier_dir(draft)
        (target / "sections.md").write_text(
            "# Sections and their citekeys\n\n| section | citekeys |\n|---|---|\n"
            "| 1. First | `gone_paper_2024` |\n"
        )
        _seed_corpus([("other_paper_2025", "Other", "unrelated text")])
        assert _drift.drift(target).missing == {"gone_paper_2024": ["1. First"]}

    def test_a_key_cited_only_in_an_evidence_body_is_not_missing(self, draft):
        dossier.init(draft, "survey")
        target = dossier.dossier_dir(draft)
        (target / "evidence.md").write_text(
            "# Kept evidence\n\n## Background\n\nSee `gone_paper_2024` for this.\n"
        )
        _seed_corpus([("other_paper_2025", "Other", "unrelated text")])
        assert _drift.drift(target).missing == {}


class TestDuplicateEvidenceBlocks:
    def test_the_first_block_is_the_one_every_reader_gets(self, doubled_evidence):
        block = _citekeys.evidence_blocks(doubled_evidence)["kept_paper_2024"]
        assert "The first reading." in block
        assert "The second reading." not in block

    def test_the_duplicate_is_counted_rather_than_swallowed(self, doubled_evidence):
        assert _citekeys.duplicate_evidence_keys(doubled_evidence) == {"kept_paper_2024": 2}

    def test_a_key_appearing_once_is_not_reported(self, grounded):
        assert _citekeys.duplicate_evidence_keys(grounded) == {}


class TestDriftCollectionScoping:
    def test_a_scoped_query_does_not_surface_a_candidate_outside_its_collection(self, draft):
        dossier.init(draft, "survey")
        target = dossier.dossier_dir(draft)
        dossier.log_retrieval(
            draft, "search", "digital twin", 15, 15, 100, collection="digital-twins"
        )
        _seed_corpus(
            [
                ("in_shelf_2024", "In shelf", "digital twin architecture", ("digital-twins",)),
                (
                    "outside_shelf_2025",
                    "Outside shelf",
                    "digital twin simulation",
                    ("other-shelf",),
                ),
            ]
        )
        report = _drift.drift(target)
        assert [c.citekey for c in report.candidates] == ["in_shelf_2024"]

    def test_a_subcollection_still_matches_its_parent(self, draft):
        dossier.init(draft, "survey")
        target = dossier.dossier_dir(draft)
        dossier.log_retrieval(
            draft, "search", "digital twin", 15, 15, 100, collection="digital-twins"
        )
        _seed_corpus(
            [
                (
                    "nested_2024",
                    "Nested",
                    "digital twin architecture",
                    ("digital-twins.modelling",),
                ),
            ]
        )
        report = _drift.drift(target)
        assert [c.citekey for c in report.candidates] == ["nested_2024"]

    def test_an_unscoped_query_still_ranks_over_the_whole_corpus(self, draft):
        dossier.init(draft, "survey")
        target = dossier.dossier_dir(draft)
        dossier.log_retrieval(draft, "search", "digital twin", 15, 15, 100)
        _seed_corpus(
            [
                ("in_shelf_2024", "In shelf", "digital twin architecture", ("digital-twins",)),
                (
                    "outside_shelf_2025",
                    "Outside shelf",
                    "digital twin simulation",
                    ("other-shelf",),
                ),
            ]
        )
        report = _drift.drift(target)
        assert {c.citekey for c in report.candidates} == {
            "in_shelf_2024",
            "outside_shelf_2025",
        }

    def test_a_ported_scope_md_covers_old_log_rows(self, draft):
        dossier.init(draft, "survey")
        target = dossier.dossier_dir(draft)
        dossier.log_retrieval(
            draft, "search", "digital twin", 15, 15, 100, collection="Digital twins > Modelling"
        )
        scope = target / "scope.md"
        line = "- collection: digital-twins   # Digital Twins\n"
        scope.write_text(scope.read_text().replace("- draft:", f"{line}- draft:", 1))
        _seed_corpus(
            [
                ("in_shelf_2024", "In shelf", "digital twin architecture", ("digital-twins",)),
                ("outside_2025", "Outside", "digital twin simulation", ("other-shelf",)),
            ]
        )
        report = _drift.drift(target)
        assert report.unresolved_collections == []
        assert [c.citekey for c in report.candidates] == ["in_shelf_2024"]

    def test_a_whole_corpus_scope_is_no_fallback(self, draft):
        dossier.init(draft, "survey")
        target = dossier.dossier_dir(draft)
        dossier.log_retrieval(draft, "search", "digital twin", 15, 15, 100, collection="Old > X")
        scope = target / "scope.md"
        line = "- collection: (whole corpus)\n"
        scope.write_text(scope.read_text().replace("- draft:", f"{line}- draft:", 1))
        _seed_corpus([("a_2024", "A", "digital twin architecture", ("digital-twins",))])
        assert _drift.drift(target).unresolved_collections == ["Old > X"]

    def test_an_unresolved_collection_is_listed_once(self, draft):
        dossier.init(draft, "survey")
        target = dossier.dossier_dir(draft)
        for query in ("digital twin", "twin architecture"):
            dossier.log_retrieval(draft, "search", query, 15, 15, 100, collection="Old > Path")
        _seed_corpus([("a_2024", "A", "digital twin architecture", ("digital-twins",))])
        assert _drift.drift(target).unresolved_collections == ["Old > Path"]

    def test_names_read_as_none_without_a_readable_ledger(self, isolated_config):
        assert _drift.Corpus([]).names == {}

    def test_a_row_predating_the_collection_column_behaves_as_corpus_wide(self, draft):
        dossier.init(draft, "survey")
        target = dossier.dossier_dir(draft)
        path = target / "retrieval.md"
        path.write_text(
            path.read_text() + "| 2026-01-01 | search | digital twin | 15 | 15 | 100 |\n"
        )
        _seed_corpus(
            [
                ("in_shelf_2024", "In shelf", "digital twin architecture", ("digital-twins",)),
                (
                    "outside_shelf_2025",
                    "Outside shelf",
                    "digital twin simulation",
                    ("other-shelf",),
                ),
            ]
        )
        report = _drift.drift(target)
        assert {c.citekey for c in report.candidates} == {
            "in_shelf_2024",
            "outside_shelf_2025",
        }


class TestEphemeralIndex:
    def test_no_retrieval_index_is_written(self, grounded):
        _seed_corpus(
            [
                ("kept_paper_2024", "Kept", "digital twin"),
                ("fresh_twin_2026", "Fresh", "digital twin"),
            ]
        )
        _drift.drift(grounded)
        assert not config.RETRIEVAL_INDEX_PATH.exists()

    def test_an_existing_retrieval_index_is_left_byte_for_byte(self, grounded):
        _seed_corpus(
            [
                ("kept_paper_2024", "Kept", "digital twin"),
                ("fresh_twin_2026", "Fresh", "digital twin"),
            ]
        )
        config.RETRIEVAL_INDEX_PATH.write_text('{"version": 1, "items": {}}')
        before = config.RETRIEVAL_INDEX_PATH.read_bytes()
        _drift.drift(grounded)
        assert config.RETRIEVAL_INDEX_PATH.read_bytes() == before

    def test_a_warm_cache_entry_is_reused_rather_than_re_tokenized(self, grounded):
        _seed_corpus([("cached_paper_2026", "Cached", "sourdough starter")])
        from chitragupta.core.corpus.retrieval import cache as retrieval_cache

        con = __import__("sqlite3").connect(config.LEDGER_PATH)
        con.row_factory = __import__("sqlite3").Row
        (row,) = con.execute("SELECT * FROM items").fetchall()
        fingerprint = retrieval_cache._fingerprint(row)
        con.close()
        config.RETRIEVAL_INDEX_PATH.write_text(
            __import__("json").dumps(
                {
                    "version": retrieval_cache._INDEX_SCHEMA_VERSION,
                    "items": {
                        "cached_paper_2026": {
                            "fingerprint": fingerprint,
                            "length": 2,
                            "term_freqs": {"digital": 1, "twin": 1},
                        }
                    },
                }
            )
        )
        report = _drift.drift(grounded)
        assert [c.citekey for c in report.candidates] == ["cached_paper_2026"]

    def test_a_stale_cache_entry_is_re_tokenized_in_memory(self, grounded):
        _seed_corpus([("fresh_twin_2026", "Fresh", "digital twin")])
        config.RETRIEVAL_INDEX_PATH.write_text(
            __import__("json").dumps(
                {
                    "version": 1,
                    "items": {
                        "fresh_twin_2026": {
                            "fingerprint": ["stale"],
                            "length": 2,
                            "term_freqs": {"sourdough": 1},
                        }
                    },
                }
            )
        )
        report = _drift.drift(grounded)
        assert [c.citekey for c in report.candidates] == ["fresh_twin_2026"]

    def test_the_ledger_is_never_created_by_a_scan(self, grounded):
        _drift.drift(grounded)
        assert not config.LEDGER_PATH.exists()


class TestDriftAll:
    def test_reports_every_dossier(self, isolated_config):
        for name in ("alpha", "beta"):
            path = config.DRAFTS_DIR / f"{name}.md"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("# x\n")
            dossier.init(path, "survey")
        _seed_corpus([("any_paper_2025", "Any", "text")])
        assert [r.name for r in dossier.drift_all()] == ["alpha", "beta"]

    def test_no_dossiers_is_an_empty_report_not_an_error(self, isolated_config):
        assert dossier.drift_all() == []

    def test_the_ledger_is_read_once_for_the_whole_sweep(self, isolated_config, monkeypatch):
        for name in ("alpha", "beta", "gamma"):
            path = config.DRAFTS_DIR / f"{name}.md"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("# x\n")
            dossier.init(path, "survey")
            dossier.log_retrieval(path, "search", "digital twin", 5, 5, 100)
        _seed_corpus([("fresh_twin_2026", "Fresh", "digital twin")])

        calls = []
        real = _drift._corpus_rows
        monkeypatch.setattr(_drift, "_corpus_rows", lambda: calls.append(1) or real())
        dossier.drift_all()
        assert len(calls) == 1


class TestDriftEdges:
    def test_a_sections_row_with_the_wrong_cell_count_is_skipped(self, grounded):
        (grounded / "sections.md").write_text(
            "# Sections\n\n| section | citekeys |\n|---|---|\n"
            "| 1. First | `kept_paper_2024` | stray fourth cell |\n"
            "| 2. Second | `also_kept_2024` |\n"
        )
        assert _citekeys.section_citekeys(grounded) == {"also_kept_2024": ["2. Second"]}

    def test_a_query_of_nothing_but_stopwords_ranks_nothing(self, grounded):
        (grounded / "retrieval.md").write_text(
            "# Retrieval calls\n\n| date | mode | query | asked | results | chars |\n"
            "|---|---|---|---|---|---|\n| 2026-01-01 | search | the and of | 5 | 5 | 100 |\n"
        )
        _seed_corpus([("kept_paper_2024", "Kept", "digital twin")])
        assert _drift.drift(grounded).candidates == []

    def test_a_dossier_outside_the_dossiers_dir_falls_back_to_its_name(self, tmp_path):
        assert dossier.dossier_name(tmp_path / "stray-dossier") == "stray-dossier"


class TestRejectedReasons:
    def test_maps_a_citekey_to_why_it_was_turned_down(self, grounded):
        assert _citekeys.rejected_reasons(grounded) == {"turned_down_2023": "off topic"}

    def test_a_row_with_the_wrong_cell_count_is_skipped(self, grounded):
        (grounded / "rejected.md").write_text(
            "# Rejected\n\n| citekey | query | why |\n|---|---|---|\n"
            "| `broken_2023` | q |\n| `good_2023` | q | a real reason |\n"
        )
        assert _citekeys.rejected_reasons(grounded) == {"good_2023": "a real reason"}

    def test_a_row_naming_no_citekey_contributes_nothing(self, grounded):
        (grounded / "rejected.md").write_text(
            "# Rejected\n\n| citekey | query | why |\n|---|---|---|\n| none yet | q | r |\n"
        )
        assert _citekeys.rejected_reasons(grounded) == {}

    def test_a_missing_file_maps_nothing(self, draft):
        assert _citekeys.rejected_reasons(dossier.dossier_dir(draft)) == {}


class TestReconsider:
    def test_a_still_matching_rejection_is_offered_back_with_its_reason(self, grounded):
        _seed_corpus(
            [
                ("kept_paper_2024", "Kept", "digital twin"),
                ("turned_down_2023", "Turned down", "digital twin everywhere"),
            ]
        )
        (entry,) = _drift.drift(grounded).reconsider
        assert (entry.citekey, entry.reason) == ("turned_down_2023", "off topic")
        assert entry.queries == ["digital twin"]

    def test_a_rejection_the_queries_no_longer_reach_is_not_offered(self, grounded):
        _seed_corpus(
            [
                ("kept_paper_2024", "Kept", "digital twin"),
                ("turned_down_2023", "Turned down", "sourdough starter hydration"),
            ]
        )
        assert _drift.drift(grounded).reconsider == []

    def test_a_bare_rejected_key_is_offered_back_not_as_new(self, grounded):
        _seed_corpus(
            [
                ("kept_paper_2024", "Kept", "digital twin"),
                ("sample_dt_sync_2023", "Sync", "digital twin everywhere"),
            ]
        )
        (grounded / "rejected.md").write_text(
            "# Rejected\n\n| citekey | query | why |\n|---|---|---|\n"
            "| sample_dt_sync_2023 (dup) | q | general |\n"
        )
        report = _drift.drift(grounded)
        assert report.candidates == []
        assert [(r.citekey, r.reason) for r in report.reconsider] == [
            ("sample_dt_sync_2023", "general")
        ]

    def test_it_never_duplicates_a_candidate(self, grounded):
        _seed_corpus(
            [
                ("kept_paper_2024", "Kept", "digital twin"),
                ("turned_down_2023", "Turned down", "digital twin"),
                ("fresh_twin_2026", "Fresh", "digital twin"),
            ]
        )
        report = _drift.drift(grounded)
        assert [c.citekey for c in report.candidates] == ["fresh_twin_2026"]
        assert [r.citekey for r in report.reconsider] == ["turned_down_2023"]

    def test_a_cited_paper_is_never_offered_for_reconsideration(self, grounded):
        (grounded / "rejected.md").write_text(
            "# Rejected\n\n| citekey | query | why |\n|---|---|---|\n"
            "| `kept_paper_2024` | digital twin | a stale row, since kept |\n"
        )
        _seed_corpus([("kept_paper_2024", "Kept", "digital twin")])
        assert _drift.drift(grounded).reconsider == []


class TestPathsOutsideTheContentTree:
    def test_draft_name_of_a_draft_outside_drafts_falls_back_to_its_stem(
        self, isolated_config, tmp_path
    ):
        stray = tmp_path / "elsewhere.md"
        assert dossier.draft_name(stray) == "elsewhere"

    def test_find_draft_of_a_dossier_outside_dossiers_finds_nothing(
        self, isolated_config, tmp_path
    ):
        assert dossier.find_draft(tmp_path / "not-a-dossier") is None


class TestUnreadableLedger:
    def test_a_ledger_that_cannot_be_opened_reports_unavailable(self, isolated_config, monkeypatch):
        fake = config.CONTENT_DIR / "ledger.sqlite"
        fake.mkdir(parents=True)
        monkeypatch.setattr(config, "LEDGER_PATH", fake)
        assert dossier._corpus_rows() is None
        assert dossier.known_citekeys() is None


class TestEvidenceBlocks:
    def test_one_block_per_citekey_heading(self, draft):
        target = _fill_dossier(draft, evidence=_TWO_BLOCKS)
        blocks = _citekeys.evidence_blocks(target)
        assert list(blocks) == ["ferko_architecting_2022", "talasila_composable_2025"]
        assert "service layer" in blocks["ferko_architecting_2022"]
        assert "composition rule" not in blocks["ferko_architecting_2022"]

    def test_a_heading_that_carries_prose_still_keys_on_the_citekey(self, draft):
        target = _fill_dossier(
            draft, evidence="## `ferko_architecting_2022` -- kept for section 3\n\nbody\n"
        )
        assert "ferko_architecting_2022" in _citekeys.evidence_blocks(target)

    def test_a_heading_without_backticks_keys_on_its_text(self, draft):
        target = _fill_dossier(draft, evidence="## ferko_architecting_2022\n\nbody\n")
        assert "ferko_architecting_2022" in _citekeys.evidence_blocks(target)

    def test_no_evidence_file_maps_nothing(self, draft):
        target = dossier.dossier_dir(draft)
        target.mkdir(parents=True)
        assert _citekeys.evidence_blocks(target) == {}


class TestCitekeysBySection:
    def test_reads_rows_in_order_and_skips_the_header(self, draft):
        target = _fill_dossier(
            draft,
            sections_rows=(
                "| 2. Failure modes | `ferko_architecting_2022`, `talasila_composable_2025` |\n"
                "| 3. Adoption | `zech_digital-twins-as--service_2024` |\n"
            ),
        )
        assert _citekeys.citekeys_by_section(target) == {
            "2. Failure modes": ["ferko_architecting_2022", "talasila_composable_2025"],
            "3. Adoption": ["zech_digital-twins-as--service_2024"],
        }

    def test_a_planned_section_with_no_citekeys_yet_is_still_a_section(self, draft):
        target = _fill_dossier(draft, sections_rows="| 4. Open questions |  |\n")
        assert _citekeys.citekeys_by_section(target) == {"4. Open questions": []}

    def test_no_sections_file_maps_nothing(self, draft):
        target = dossier.dossier_dir(draft)
        target.mkdir(parents=True)
        assert _citekeys.citekeys_by_section(target) == {}

    def test_a_hand_mangled_row_is_skipped_rather_than_fatal(self, draft):
        target = _fill_dossier(
            draft,
            sections_rows=(
                "| 2. Failure modes | `ferko_architecting_2022` |\n"
                "| 3. Adoption | `a_b_2024` | stray fourth cell |\n"
            ),
        )
        assert list(_citekeys.citekeys_by_section(target)) == ["2. Failure modes"]


class TestBrief:
    def test_resolves_the_citekeys_it_is_given_in_order(self, draft):
        target = _fill_dossier(draft, evidence=_TWO_BLOCKS)
        report = _brief.brief(
            target, citekeys=["talasila_composable_2025", "ferko_architecting_2022"]
        )
        assert [key for key, _ in report.blocks] == [
            "talasila_composable_2025",
            "ferko_architecting_2022",
        ]
        assert report.missing == []

    def test_a_citekey_with_no_block_is_reported_not_dropped(self, draft):
        target = _fill_dossier(draft, evidence=_TWO_BLOCKS)
        report = _brief.brief(target, citekeys=["ferko_architecting_2022", "never_seen_2020"])
        assert [key for key, _ in report.blocks] == ["ferko_architecting_2022"]
        assert report.missing == ["never_seen_2020"]

    def test_resolves_a_section_through_sections_md(self, draft):
        target = _fill_dossier(
            draft,
            evidence=_TWO_BLOCKS,
            sections_rows=(
                "| 2. Failure modes | `ferko_architecting_2022` |\n"
                "| 3. Adoption | `talasila_composable_2025` |\n"
            ),
        )
        report = _brief.brief(target, section="2. Failure modes")
        assert report.section == "2. Failure modes"
        assert [key for key, _ in report.blocks] == ["ferko_architecting_2022"]

    def test_a_section_matches_on_its_title_without_its_numbering(self, draft):
        target = _fill_dossier(
            draft,
            evidence=_TWO_BLOCKS,
            sections_rows=("| 2. Failure modes | `ferko_architecting_2022` |\n"),
        )
        report = _brief.brief(target, section="failure modes")
        assert report.section == "2. Failure modes"

    def test_an_ambiguous_section_matches_nothing_and_offers_the_candidates(self, draft):
        target = _fill_dossier(
            draft,
            evidence=_TWO_BLOCKS,
            sections_rows=(
                "| 2. Failure modes in practice | `ferko_architecting_2022` |\n"
                "| 3. Failure modes in theory | `talasila_composable_2025` |\n"
            ),
        )
        report = _brief.brief(target, section="failure modes")
        assert report.section is None
        assert len(report.known_sections) == 2

    def test_a_section_and_citekeys_together_are_the_union_without_repeats(self, draft):
        target = _fill_dossier(
            draft,
            evidence=_TWO_BLOCKS,
            sections_rows=("| 2. Failure modes | `ferko_architecting_2022` |\n"),
        )
        report = _brief.brief(
            target,
            citekeys=["ferko_architecting_2022", "talasila_composable_2025"],
            section="2. Failure modes",
        )
        assert [key for key, _ in report.blocks] == [
            "ferko_architecting_2022",
            "talasila_composable_2025",
        ]

    def test_a_section_with_no_evidence_transcribed_resolves_to_nothing(self, draft):
        target = _fill_dossier(
            draft, sections_rows=("| 2. Failure modes | `ferko_architecting_2022` |\n")
        )
        report = _brief.brief(target, section="2. Failure modes")
        assert report.blocks == []
        assert report.missing == ["ferko_architecting_2022"]


class TestAttributeCitekeys:
    MD = ATTRIBUTED_DRAFT

    def test_latex_mode_keeps_a_citation_between_latex_quotes(self):
        text = (
            "\\section{1. Background}\n"
            "\n"
            "The ``digital twin'' approach \\citep{a_one_2024} extends "
            "the ``model'' view.\n"
        )
        per_section, unattributed = _sections.attribute_citekeys(text, latex=True)
        assert unattributed == []
        assert [(s.title, keys) for s, keys in per_section] == [("1. Background", ["a_one_2024"])]

    def test_each_citekey_lands_in_the_section_that_cites_it(self):
        per_section, unattributed = _sections.attribute_citekeys(self.MD)
        assert [(section.title, keys) for section, keys in per_section] == [
            ("Title", []),
            ("1. Background", ["a_one_2024", "b_two_2024"]),
            ("2. Results", ["c_three_2022"]),
        ]
        assert unattributed == ["early_2020"]

    def test_a_key_cited_twice_in_one_section_appears_once(self):
        per_section, _ = _sections.attribute_citekeys(self.MD)
        background = dict((s.title, keys) for s, keys in per_section)["1. Background"]
        assert background.count("a_one_2024") == 1

    def test_a_citekey_inside_a_fence_is_not_attributed(self):
        per_section, unattributed = _sections.attribute_citekeys(self.MD)
        every = [key for _, keys in per_section for key in keys] + unattributed
        assert "fenced_9999" not in every

    def test_the_latex_syntax_is_read_too(self):
        tex = (
            "\\section{Intro}\n"
            "A claim \\citep{a_one_2024} and \\citet{b_two_2024}.\n"
            "\\subsection{Detail}\n"
            "\\begin{verbatim}\n"
            "\\citep{verbatim_0000}\n"
            "\\end{verbatim}\n"
            "Another \\citep{a_one_2024}.\n"
        )
        per_section, unattributed = _sections.attribute_citekeys(tex)
        assert [(section.title, keys) for section, keys in per_section] == [
            ("Intro", ["a_one_2024", "b_two_2024"]),
            ("Detail", ["a_one_2024"]),
        ]
        assert unattributed == []

    def test_a_key_cited_twice_above_every_heading_is_reported_once(self):
        text = "Prose [@a_one_2024], and again [@a_one_2024].\n\n## 1. First\n\ntext\n"
        _, unattributed = _sections.attribute_citekeys(text)
        assert unattributed == ["a_one_2024"]

    def test_a_draft_with_no_headings_attributes_nothing(self):
        per_section, unattributed = _sections.attribute_citekeys("Just prose [@a_one_2024].\n")
        assert per_section == []
        assert unattributed == ["a_one_2024"]


class TestSectionsMarkdown:
    def test_it_writes_the_template_and_one_row_per_section(self):
        table = _sections.sections_markdown(TestAttributeCitekeys.MD)
        assert table.startswith("# Sections and their citekeys")
        assert "| section | citekeys |" in table
        assert "| 1. Background | `a_one_2024`, `b_two_2024` |" in table
        assert "| 2. Results | `c_three_2022` |" in table
        assert "| Title |  |" in table

    def test_it_round_trips_through_the_reader(self, tmp_path):
        (tmp_path / "sections.md").write_text(
            _sections.sections_markdown(TestAttributeCitekeys.MD), encoding="utf-8"
        )
        assert _citekeys.citekeys_by_section(tmp_path) == {
            "Title": [],
            "1. Background": ["a_one_2024", "b_two_2024"],
            "2. Results": ["c_three_2022"],
        }

    def test_a_pipe_in_a_heading_survives_the_round_trip(self, tmp_path):
        text = "## Results | caveats\n\nA claim [@a_one_2024].\n"
        (tmp_path / "sections.md").write_text(_sections.sections_markdown(text), encoding="utf-8")
        assert r"| Results \| caveats |" in (tmp_path / "sections.md").read_text()
        assert _citekeys.citekeys_by_section(tmp_path) == {
            "Results | caveats": ["a_one_2024"],
        }
        assert list(_citekeys.citekeys_by_section(tmp_path)) == [
            section.title for section in dossier.sections(text)
        ]


class TestEvidenceBlockSpans:
    def _spans(self, draft, text):
        dossier.init(draft, "survey")
        target = dossier.dossier_dir(draft)
        (target / "evidence.md").write_text(text, encoding="utf-8", newline="")
        return target, _citekeys.evidence_block_spans(target)

    def test_crlf_endings_still_span_exactly(self, draft):
        text = "## `a_2024`\r\nrelevance: one\r\n\r\n## `b_2024`\r\nrelevance: two\r\n"
        target, spans = self._spans(draft, text)
        assert spans == {"a_2024": (0, 3), "b_2024": (3, 5)}
        with (target / "evidence.md").open(encoding="utf-8", newline="") as handle:
            raw = handle.read()
        lines = raw.splitlines(keepends=True)
        start, end = spans["a_2024"]
        assert "".join(lines[start:end]) == "## `a_2024`\r\nrelevance: one\r\n\r\n"
        assert "".join(lines[:start] + lines[end:]) == ("## `b_2024`\r\nrelevance: two\r\n")

    def test_no_trailing_newline_spans_the_last_block(self, draft):
        text = "## `a_2024`\nrelevance: one\n\n## `b_2024`\nrelevance: two"
        _target, spans = self._spans(draft, text)
        assert spans["b_2024"] == (3, 5)

    def test_trailing_whitespace_on_the_final_line(self, draft):
        text = "## `a_2024`\nrelevance: one\n\n## `b_2024`\nrelevance: two   \n"
        _target, spans = self._spans(draft, text)
        assert spans["b_2024"] == (3, 5)

    def test_a_blank_line_run_belongs_to_the_block_above(self, draft):
        text = "## `a_2024`\nrelevance: one\n\n\n\n## `b_2024`\nrelevance: two\n"
        _target, spans = self._spans(draft, text)
        assert spans["a_2024"] == (0, 5)
        assert spans["b_2024"] == (5, 7)

    def test_no_evidence_file_spans_nothing(self, draft):
        dossier.init(draft, "survey")
        target = dossier.dossier_dir(draft)
        (target / "evidence.md").unlink()
        assert _citekeys.evidence_block_spans(target) == {}

    def test_a_duplicate_key_keeps_the_first_span(self, draft):
        text = "## `a_2024`\nfirst\n\n## `a_2024`\nsecond\n"
        _target, spans = self._spans(draft, text)
        assert spans == {"a_2024": (0, 3)}


class TestPruneEvidence:
    def test_a_dry_run_writes_nothing_at_all(self, draft):
        target = prune_fixture(draft)
        path = target / "evidence.md"
        before, before_mtime = path.read_bytes(), path.stat().st_mtime_ns

        report = _prune.prune_evidence(draft, None, apply=False)

        assert report == {"cut_2023": "would remove"}
        assert path.read_bytes() == before, "a dry run must not rewrite the file"
        assert path.stat().st_mtime_ns == before_mtime, "nor touch its mtime"

    def test_apply_removes_only_the_orphaned_span(self, draft):
        target = prune_fixture(draft)
        path = target / "evidence.md"

        report = _prune.prune_evidence(draft, None, apply=True)

        assert report == {"cut_2023": "removed"}
        assert path.read_text(encoding="utf-8") == (
            "# Evidence\n\n## `kept_2024`\n\n- relevance: still cited\n\n"
        ), "the residue rule: the span, blank separator included, and nothing else"

    def test_a_still_cited_citekey_is_refused_by_name(self, draft):
        prune_fixture(draft)
        report = _prune.prune_evidence(draft, {"kept_2024"}, apply=True)
        assert report == {"kept_2024": "still cited -- not an orphan"}

    def test_an_unknown_citekey_is_refused_by_name(self, draft):
        prune_fixture(draft)
        report = _prune.prune_evidence(draft, {"never_heard_of_2019"}, apply=True)
        assert report == {"never_heard_of_2019": "not recorded in this dossier"}

    def test_apply_preserves_crlf_endings_in_the_surviving_text(self, draft):
        dossier.init(draft, "survey")
        target = dossier.dossier_dir(draft)
        path = target / "evidence.md"
        path.write_text(
            "# Evidence\r\n\r\n## `kept_2024`\r\n\r\n- relevance: cited\r\n\r\n"
            "## `cut_2023`\r\n\r\n- relevance: deleted\r\n",
            encoding="utf-8",
            newline="",
        )
        draft.write_text("# S\n\n## 1. First\n\nStanding [@kept_2024].\n", encoding="utf-8")

        assert _prune.prune_evidence(draft, None, apply=True) == {"cut_2023": "removed"}

        with path.open(encoding="utf-8", newline="") as handle:
            raw = handle.read()
        assert raw == "# Evidence\r\n\r\n## `kept_2024`\r\n\r\n- relevance: cited\r\n\r\n"
        assert "\r\n" in raw, "the file's own endings must survive a prune"

    def test_a_cited_sections_only_citekey_is_not_called_unrecorded(self, draft):
        dossier.init(draft, "survey")
        target = dossier.dossier_dir(draft)
        (target / "sections.md").write_text(
            dossier._SECTIONS_TEMPLATE + "| 1. First | `cited_2024` |\n", encoding="utf-8"
        )
        draft.write_text("# S\n\n## 1. First\n\nStanding [@cited_2024].\n", encoding="utf-8")
        report = _prune.prune_evidence(draft, {"cited_2024"}, apply=True)
        assert report == {"cited_2024": "still cited -- not an orphan"}

    def test_a_sections_only_orphan_names_the_other_command(self, draft):
        dossier.init(draft, "survey")
        target = dossier.dossier_dir(draft)
        (target / "sections.md").write_text(
            dossier._SECTIONS_TEMPLATE + "| 1. First | `row_only_2021` |\n", encoding="utf-8"
        )
        report = _prune.prune_evidence(draft, {"row_only_2021"}, apply=True)
        assert "sections --citekeys --write" in report["row_only_2021"]

    def test_a_duplicated_block_is_refused_not_half_pruned(self, draft):
        dossier.init(draft, "survey")
        target = dossier.dossier_dir(draft)
        path = target / "evidence.md"
        path.write_text(
            "## `twice_2024`\n\n- relevance: one\n\n## `twice_2024`\n\n- relevance: two\n",
            encoding="utf-8",
        )
        before = path.read_bytes()

        report = _prune.prune_evidence(draft, None, apply=True)

        assert "2 blocks" in report["twice_2024"]
        assert path.read_bytes() == before

    def test_rejected_md_is_never_a_prune_target(self, draft):
        dossier.init(draft, "survey")
        target = dossier.dossier_dir(draft)
        rejected = target / "rejected.md"
        rejected.write_text(
            "| citekey | title | reason |\n|---|---|---|\n"
            "| `declined_2020` | A Paper | about a different field |\n",
            encoding="utf-8",
        )
        before = rejected.read_bytes()

        report = _prune.prune_evidence(draft, None, apply=True)

        assert report == {}, "a declined paper is not an orphan"
        assert rejected.read_bytes() == before

    def test_a_dossier_with_no_evidence_file_prunes_nothing(self, draft):
        dossier.init(draft, "survey")
        (dossier.dossier_dir(draft) / "evidence.md").unlink()
        assert _prune.prune_evidence(draft, None, apply=True) == {}


class TestEvidenceBlocksCoexistence:
    def test_a_new_shape_block_round_trips(self, draft):
        target = _fill_dossier(
            draft,
            evidence=(
                "## `talasila_realising_2024`\n\n"
                "- relevance: names the synchronization requirement\n"
                "- claim: a digital twin must stay synchronized with its physical "
                "counterpart to remain valid\n"
                '- quote: "a digital twin that drifts from its physical counterpart '
                'is no longer trustworthy"\n'
            ),
        )
        block = _citekeys.evidence_blocks(target)["talasila_realising_2024"]
        assert "claim:" in block
        assert "quote:" in block

    def test_a_legacy_support_only_block_still_round_trips(self, draft):
        target = _fill_dossier(draft, evidence=_TWO_BLOCKS)
        blocks = _citekeys.evidence_blocks(target)
        assert "support:" in blocks["ferko_architecting_2022"]


class TestOverlapScore:
    QUOTE = OVERLAP_QUOTE
    REWORDED = OVERLAP_REWORDED
    RESTATED = OVERLAP_RESTATED

    def test_a_reworded_quote_scores_at_or_above_the_threshold(self):
        score = _evidence_check.overlap_score(self.REWORDED, self.QUOTE)
        assert score is not None
        assert score >= _evidence_check._OVERLAP_THRESHOLD

    def test_a_genuine_restatement_scores_below_the_threshold(self):
        score = _evidence_check.overlap_score(self.RESTATED, self.QUOTE)
        assert score is not None
        assert score < _evidence_check._OVERLAP_THRESHOLD

    def test_a_quote_shorter_than_one_bigram_has_nothing_to_compare(self):
        assert _evidence_check.overlap_score("the twins compose from parts", "twins") is None

    def test_a_short_quote_quantizes_to_whole_steps(self):
        assert _evidence_check.overlap_score("the twins compose from parts", "twins compose") == 1.0
        assert _evidence_check.overlap_score("a reusable module design", "twins compose") == 0.0


_LEGACY_SUPPORT_ONLY_BLOCK = (
    "## `talasila_composable_2025`\n\n"
    "- relevance: the composition rule the section leans on\n"
    '- support: "twins compose from tool-agnostic parts"\n'
)
_CLAIM_WITHOUT_QUOTE_BLOCK = (
    "## `smith_x_2024`\n\n- relevance: why this matters\n- claim: a claim with no quote recorded\n"
)


class TestRewordedClaims:
    def test_flags_a_reworded_quote(self, draft):
        target = _fill_dossier(draft, evidence=_REWORDED_BLOCK)
        assert "talasila_realising_2024" in _evidence_check.reworded_claims(target)

    def test_stays_silent_on_a_genuine_restatement(self, draft):
        target = _fill_dossier(draft, evidence=_RESTATED_BLOCK)
        assert _evidence_check.reworded_claims(target) == {}

    def test_a_legacy_support_only_block_has_nothing_to_check(self, draft):
        target = _fill_dossier(draft, evidence=_LEGACY_SUPPORT_ONLY_BLOCK)
        assert _evidence_check.reworded_claims(target) == {}

    def test_a_claim_with_no_recorded_quote_has_nothing_to_check(self, draft):
        target = _fill_dossier(draft, evidence=_CLAIM_WITHOUT_QUOTE_BLOCK)
        assert _evidence_check.reworded_claims(target) == {}

    def test_a_field_typed_with_no_value_is_dropped_not_recorded_empty(self, draft):
        target = _fill_dossier(
            draft,
            evidence=(
                f"## `talasila_realising_2024`\n\n- claim:\n- quote: {TestOverlapScore.QUOTE}\n"
            ),
        )
        assert _evidence_check.reworded_claims(target) == {}

    def test_no_evidence_file_flags_nothing(self, draft):
        target = dossier.dossier_dir(draft)
        target.mkdir(parents=True)
        assert _evidence_check.reworded_claims(target) == {}


class TestSeveralQuotes:
    def test_every_quote_is_read_in_file_order_and_a_repeat_counted_once(self):
        block = "claim: c\nquote: first span\nrelevance: r\nquote: second span\nquote: first span\n"
        assert _evidence_check.quotes(block) == ["first span", "second span"]

    def test_fields_still_returns_the_first_value_of_each(self):
        assert _evidence_check.fields("quote: one\nquote: two\n")["quote"] == "one"

    @pytest.mark.parametrize(
        "written",
        [
            "the span (p. 24)",
            "the span (p.24)",
            "the span (pp. 12-13)",
            "the span (pp. 12\u201313)",
            "the span (page 24)",
            "the span [p. 24]",
            "the span (P. 24)",
            '"the span"',
            "\u201cthe span\u201d",
            '"the span" (p. 24)',
            '"the span (p. 24)"',
            "the span (p. 24).",
        ],
    )
    def test_a_page_locator_and_surrounding_marks_come_off(self, written):
        assert _evidence_check.normalise_quote(written) == "the span"

    @pytest.mark.parametrize(
        "kept",
        [
            "\u201cTwin\u201d is used loosely, as is \u201cshadow\u201d",
            '"Twin" is used loosely, as is "shadow"',
            "the span (p. 24) and then more",
            "see section 3 (24)",
            '"unclosed span',
            "a property every twin satisfies (P1)",
            "as the primary study reports [P12]",
            "the span (p3)",
        ],
    )
    def test_a_mark_or_number_that_belongs_to_the_text_stays(self, kept):
        assert _evidence_check.normalise_quote(kept) == kept

    def test_a_quote_that_normalises_to_nothing_is_dropped(self):
        assert _evidence_check.quotes('quote: "" (p. 3)\n') == []

    def test_a_repeated_single_valued_field_is_reported(self):
        block = "claim: one\nclaim: two\nrelevance: r\nquote: a\nquote: b\n"
        assert _evidence_check.repeated_fields(block) == {"claim": 2}

    def test_a_legacy_block_with_support_and_quote_is_not_a_repeat(self):
        assert _evidence_check.repeated_fields("support: a window\nquote: a span\n") == {}

    def test_each_quote_is_compared_with_the_claim(self, draft):
        target = _fill_dossier(
            draft,
            evidence=(
                "## `talasila_realising_2024`\n\n"
                f"claim: {TestOverlapScore.REWORDED}\n"
                "quote: an unrelated sentence about tooling choices\n"
                f"quote: {TestOverlapScore.QUOTE}\n"
            ),
        )
        [(index, of, _)] = _evidence_check.reworded_claims(target)["talasila_realising_2024"]
        assert (index, of) == (2, 2)


class TestAValueEndsAtTheNextFieldLine:
    def test_a_bulleted_note_under_a_wrapped_quote_is_not_quoted(self):
        block = (
            "- claim: c\n"
            "- quote: a crude model with two-way automatic flow\n"
            "  is a twin\n"
            "- used in: Section 2\n"
        )
        assert _evidence_check.quotes(block) == [
            "a crude model with two-way automatic flow\n  is a twin"
        ]

    def test_a_bare_note_ends_the_quote_and_a_later_quote_still_counts(self):
        block = "quote: one span\nnote: strongest line\npage: 24\nquote: two span\n"
        assert _evidence_check.quotes(block) == ["one span", "two span"]

    def test_it_ends_a_claim_the_same_way(self):
        block = "- claim: the source says so\n- used in: Section 2\n"
        assert _evidence_check.fields(block)["claim"] == "the source says so"

    @pytest.mark.parametrize(
        "continuation",
        [
            "and the second line",
            "Definition: a language with formal syntax",
            "  concepts: model, data and service",
            "the rest of this list: a colon after five words",
        ],
    )
    def test_a_wrapped_line_that_is_not_a_field_continues_it(self, continuation):
        assert _evidence_check.quotes(f"quote: the first line\n{continuation}\n") == [
            f"the first line\n{continuation}"
        ]

    @pytest.mark.parametrize(
        "block", ["quote:\n- used in: Section 2\n", "quote:\nnote: strongest line\n"]
    )
    def test_an_empty_field_does_not_take_the_note_below_it(self, block):
        assert _evidence_check.quotes(block) == []

    def test_a_value_may_still_start_on_the_next_line(self):
        assert _evidence_check.quotes("quote:\n  the span itself\n") == ["the span itself"]

    def test_a_field_shaped_first_line_is_the_value_itself(self):
        assert _evidence_check.quotes("quote: note: kept as written\n") == ["note: kept as written"]


class TestRecordedDraftDigest:
    def test_a_freshly_initialised_dossier_has_none_recorded(self, draft):
        dossier.init(draft, "survey")
        assert _draft_fingerprint.recorded_draft_digest(dossier.dossier_dir(draft)) is None

    def test_no_dossier_at_all_has_none_recorded(self, draft):
        assert _draft_fingerprint.recorded_draft_digest(dossier.dossier_dir(draft)) is None

    def test_a_hand_written_line_outside_the_recognised_shape_is_none(self, draft):
        dossier.init(draft, "survey")
        scope = dossier.dossier_dir(draft) / "scope.md"
        scope.write_text(scope.read_text(encoding="utf-8") + "\n- draft digest: some day\n")
        assert _draft_fingerprint.recorded_draft_digest(dossier.dossier_dir(draft)) is None


class TestStamp:
    def test_records_the_drafts_current_digest(self, draft):
        dossier.init(draft, "survey")
        _draft_fingerprint.stamp(draft)
        target = dossier.dossier_dir(draft)
        from chitragupta.core.draft.spec import digest as text_digest

        assert _draft_fingerprint.recorded_draft_digest(target) == text_digest(
            draft.read_text(encoding="utf-8")
        )

    def test_rewrites_the_line_in_place_rather_than_duplicating_it(self, draft):
        dossier.init(draft, "survey")
        _draft_fingerprint.stamp(draft)
        draft.write_text(draft.read_text(encoding="utf-8") + "\nOne more paragraph.\n")
        _draft_fingerprint.stamp(draft)
        scope_text = (dossier.dossier_dir(draft) / "scope.md").read_text(encoding="utf-8")
        assert scope_text.count("draft digest:") == 1

    def test_appends_the_line_to_a_dossier_that_predates_this_field(self, draft):
        dossier.init(draft, "survey")
        scope = dossier.dossier_dir(draft) / "scope.md"
        scope.write_text(scope.read_text(encoding="utf-8").replace("- draft digest:", "- x:"))
        _draft_fingerprint.stamp(draft)
        assert _draft_fingerprint.recorded_draft_digest(dossier.dossier_dir(draft)) is not None

    def test_refuses_a_draft_with_no_dossier(self, draft):
        with pytest.raises(FileNotFoundError):
            _draft_fingerprint.stamp(draft)

    def test_refuses_a_draft_file_that_does_not_exist(self, draft):
        dossier.init(draft, "survey")
        draft.unlink()
        with pytest.raises(FileNotFoundError, match="No draft at"):
            _draft_fingerprint.stamp(draft)


class TestDraftStaleness:
    def test_never_stamped_reports_no_findings(self, draft):
        dossier.init(draft, "survey")
        report = _draft_fingerprint.staleness(draft)
        assert report.recorded_digest is None
        assert not report.changed
        assert report.missing_evidence == []

    def test_unchanged_since_stamp_reports_no_findings(self, draft):
        dossier.init(draft, "survey")
        _draft_fingerprint.stamp(draft)
        report = _draft_fingerprint.staleness(draft)
        assert not report.changed
        assert report.missing_evidence == []

    def test_a_hand_added_citation_with_no_evidence_block_is_missing(self, draft):
        dossier.init(draft, "survey")
        _draft_fingerprint.stamp(draft)
        draft.write_text(draft.read_text(encoding="utf-8") + "\nNew claim [@new_paper_2024].\n")
        report = _draft_fingerprint.staleness(draft)
        assert report.changed
        assert report.missing_evidence == ["new_paper_2024"]
        assert report.orphaned_evidence == []

    def test_a_deleted_citation_leaves_its_evidence_block_orphaned(self, draft):
        target = _fill_dossier(draft, evidence=_TWO_BLOCKS)
        draft.write_text(
            draft.read_text(encoding="utf-8")
            + "\n[@ferko_architecting_2022] [@talasila_composable_2025]\n"
        )
        _draft_fingerprint.stamp(draft)
        draft.write_text(
            draft.read_text(encoding="utf-8").replace(
                "[@ferko_architecting_2022] [@talasila_composable_2025]",
                "[@talasila_composable_2025]",
            )
        )
        report = _draft_fingerprint.staleness(draft)
        assert report.orphaned_evidence == ["ferko_architecting_2022"]
        assert report.missing_evidence == []
        assert target == dossier.dossier_dir(draft)

    def test_a_renamed_heading_is_both_new_and_stale(self, draft):
        dossier.init(draft, "survey")
        target = dossier.dossier_dir(draft)
        (target / "sections.md").write_text(
            _sections.sections_markdown(draft.read_text(encoding="utf-8")), encoding="utf-8"
        )
        _draft_fingerprint.stamp(draft)
        text = draft.read_text(encoding="utf-8").replace("## 1. First", "## 1. Renamed")
        draft.write_text(text)
        report = _draft_fingerprint.staleness(draft)
        assert report.new_headings == ["1. Renamed"]
        assert report.stale_section_rows == ["1. First"]

    def test_an_orphaned_math_row_is_reported(self, draft):
        dossier.init(draft, "survey")
        draft.write_text(draft.read_text(encoding="utf-8") + "\nSpeed `k = 4`.\n")
        (dossier.dossier_dir(draft) / "math.md").write_text("| `k = 4` | `k = 4` |\n")
        _draft_fingerprint.stamp(draft)
        draft.write_text(draft.read_text(encoding="utf-8").replace("Speed `k = 4`.\n", ""))
        report = _draft_fingerprint.staleness(draft)
        assert len(report.desynced_math) == 1
        assert "appears nowhere in the draft" in report.desynced_math[0]

    def test_a_math_gap_is_not_reported_as_desync(self, draft):
        dossier.init(draft, "survey")
        draft.write_text(draft.read_text(encoding="utf-8") + "\nSpeed `k = 4`.\n")
        (dossier.dossier_dir(draft) / "math.md").write_text("| `k = 4` | `k = 4` |\n")
        _draft_fingerprint.stamp(draft)
        draft.write_text(draft.read_text(encoding="utf-8") + "\nRate `tau = 2`.\n")
        report = _draft_fingerprint.staleness(draft)
        assert report.desynced_math == []


class TestRecordedButUncited:
    def test_an_unstamped_dossier_still_reports(self, draft):
        target = _fill_dossier(draft, evidence=_TWO_BLOCKS)
        assert _draft_fingerprint.recorded_draft_digest(target) is None
        assert _draft_fingerprint.staleness(draft).orphaned_evidence == []
        found = _draft_fingerprint.recorded_but_uncited(draft)
        assert found == {
            "ferko_architecting_2022": ["evidence"],
            "talasila_composable_2025": ["evidence"],
        }

    def test_a_cited_citekey_is_not_reported(self, draft):
        _fill_dossier(draft, evidence=_TWO_BLOCKS)
        draft.write_text(
            draft.read_text(encoding="utf-8") + "\n[@ferko_architecting_2022]\n",
            encoding="utf-8",
        )
        found = _draft_fingerprint.recorded_but_uncited(draft)
        assert "ferko_architecting_2022" not in found
        assert found["talasila_composable_2025"] == ["evidence"]

    def test_a_sections_row_is_reported_too(self, draft):
        _fill_dossier(draft, sections_rows="| 1. First | `ferko_architecting_2022` |\n")
        assert _draft_fingerprint.recorded_but_uncited(draft) == {
            "ferko_architecting_2022": ["sections"]
        }

    def test_both_surfaces_are_named_for_one_citekey(self, draft):
        _fill_dossier(
            draft,
            evidence=_TWO_BLOCKS,
            sections_rows="| 1. First | `ferko_architecting_2022` |\n",
        )
        found = _draft_fingerprint.recorded_but_uncited(draft)
        assert found["ferko_architecting_2022"] == ["evidence", "sections"]

    def test_a_dossier_recording_nothing_reports_nothing(self, draft):
        dossier.init(draft, "survey")
        assert _draft_fingerprint.recorded_but_uncited(draft) == {}


class TestStatusLines:
    def test_never_recorded(self, draft):
        dossier.init(draft, "survey")
        report = _draft_fingerprint.staleness(draft)
        lines = _draft_fingerprint.status_lines(report)
        assert "not recorded" in lines[1]

    def test_unchanged(self, draft):
        dossier.init(draft, "survey")
        _draft_fingerprint.stamp(draft)
        report = _draft_fingerprint.staleness(draft)
        lines = _draft_fingerprint.status_lines(report)
        assert "unchanged since last stamp" in lines[1]

    def test_changed_with_no_specific_findings_still_says_changed(self, draft):
        dossier.init(draft, "survey")
        target = dossier.dossier_dir(draft)
        (target / "sections.md").write_text(
            _sections.sections_markdown(draft.read_text(encoding="utf-8")), encoding="utf-8"
        )
        _draft_fingerprint.stamp(draft)
        draft.write_text(draft.read_text(encoding="utf-8") + "\nA tightened sentence.\n")
        report = _draft_fingerprint.staleness(draft)
        lines = _draft_fingerprint.status_lines(report)
        assert any("CHANGED since last stamp" in line for line in lines)
        assert len(lines) == 2

    def test_every_finding_class_gets_its_own_line(self, draft):
        report = _draft_fingerprint.Staleness(
            recorded_digest="a" * 12,
            current_digest="b" * 12,
            missing_evidence=["new_paper_2024"],
            orphaned_evidence=["old_paper_2020"],
            new_headings=["1. Renamed"],
            stale_section_rows=["1. First"],
            desynced_math=["`k = 4` has a row in math.md but appears nowhere in the draft"],
        )
        lines = "\n".join(_draft_fingerprint.status_lines(report))
        assert "`new_paper_2024` is cited but has no evidence.md block" in lines
        assert "`old_paper_2020` has an evidence.md block but is no longer cited" in lines
        assert '"1. Renamed" is a heading with no row in sections.md' in lines
        assert '"1. First" has a sections.md row but no matching heading' in lines
        assert "appears nowhere in the draft" in lines


class TestWhatCountsAsDeclared:
    def test_a_heading_with_a_trailing_note_still_declares(self, draft):
        dossier.init(draft, "survey")
        target = dossier.dossier_dir(draft)
        (target / "evidence.md").write_text(
            "# Kept evidence\n\n## `Doe2024` -- kept for section 3\n\nWhy kept.\n"
        )
        assert _citekeys.declared_citekeys(target) == {"Doe2024"}

    def test_a_prose_heading_declares_nothing(self, draft):
        dossier.init(draft, "survey")
        target = dossier.dossier_dir(draft)
        (target / "evidence.md").write_text(
            "# Kept evidence\n\n## Papers about `Doe2024` and others\n\nNotes.\n"
        )
        assert _citekeys.declared_citekeys(target) == set()

    def test_a_dossier_with_no_evidence_file_declares_nothing(self, draft):
        dossier.init(draft, "survey")
        target = dossier.dossier_dir(draft)
        (target / "evidence.md").unlink()
        assert _citekeys.declared_citekeys(target) == set()


class TestPassingKnownOnlyEverAdds:
    @pytest.mark.parametrize(
        "text",
        [
            "@smith_x_2024:",
            "@smith_x_2024-",
            "@smith_x_2024.v2",
            "cites `kept_paper_2024`-style rows",
            "`a_b_2024` and `c_d_2025`",
            "prose with no citekey at all",
        ],
    )
    def test_a_known_set_never_removes_a_strictly_matched_key(self, text):
        strict = set(_citekey_tokens._citekeys(text))
        assert strict <= set(_citekey_tokens._citekeys(text, set()))
        assert strict <= set(_citekey_tokens._citekeys(text, {"Doe2024"}))

    def test_a_key_is_not_reported_twice_when_both_scans_see_it(self):
        assert _citekey_tokens._citekeys("`a_b_2024`", {"a_b_2024"}) == ["a_b_2024"]


_SAMPLE_DRAFTS = sorted(
    path
    for path in (REPO_ROOT / "docs" / "examples" / "sample-project" / "content" / "drafts").rglob(
        "*"
    )
    if path.suffix in (".md", ".tex")
)


@pytest.mark.parametrize("draft", _SAMPLE_DRAFTS, ids=lambda path: path.name)
def test_a_draft_with_no_setext_heading_keeps_its_sections_byte_for_byte(draft, monkeypatch):
    text = draft.read_text(encoding="utf-8")
    latex = draft.suffix == ".tex"

    def printed():
        outline = [section.__dict__ for section in _sections.sections(text, latex=latex)]
        return repr(outline), _sections.sections_markdown(text, latex=latex)

    after = printed()
    read = _sections.read
    monkeypatch.setattr(
        _sections,
        "read",
        lambda text, *, latex: [e for e in read(text, latex=latex) if e.kind != "underlined"],
    )
    assert printed() == after
