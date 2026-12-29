import re

import pytest

from chitragupta.core import config
from chitragupta.core import acronyms
from chitragupta.core.draft import dossier
from chitragupta.core.draft.dossier import _upkeep
from chitragupta.core.draft.dossier._acronyms import build_dossier_acronyms_suggest
from chitragupta.core.draft.dossier._prune import build_dossier_prune
from chitragupta.core.draft.dossier._renames import build_dossier_apply_renames
from chitragupta.core.draft.dossier._retrieval import log_retrieval
from chitragupta.core.refusals import NotFound, UsageRefused
from tests.conftest import seed_renames
from tests.kits.draft import PRUNE_EVIDENCE, REWORDED_BLOCK, seed_corpus, write_glossary


@pytest.fixture
def draft(renames_draft):
    return renames_draft


def one(draft, job):
    (found,) = _upkeep.build_dossier_upkeep(str(draft), job=job)["jobs"]
    return found


def state(draft, job):
    found = next(e for e in _upkeep.build_dossier_upkeep(str(draft))["jobs"] if e["job"] == job)
    assert found["lines"] == []
    assert job == "corpus" or found["more"] == bool(one(draft, job)["lines"])
    return found["said"], found["found"]


def records_the_corpus(draft):
    scope = dossier.dossier_dir(draft) / "scope.md"
    keys = dossier.known_citekeys()
    line = f"- corpus: {len(keys)} citekeys, digest `{dossier.digest(keys)}`"
    text = scope.read_text(encoding="utf-8")
    scope.write_text(re.sub(r"(?m)^- corpus:.*$", line, text), encoding="utf-8")


def evidence(draft, text):
    (dossier.dossier_dir(draft) / "evidence.md").write_text(text, encoding="utf-8")


class TestTheJobs:
    def test_they_come_in_the_pages_order(self, draft):
        seed_renames([], [])
        payload = _upkeep.build_dossier_upkeep(str(draft))
        assert payload["draft"] == dossier.draft_relpath(draft)
        assert [each["job"] for each in payload["jobs"]] == list(_upkeep.JOBS)

    def test_a_draft_that_is_not_there_is_refused(self, isolated_config):
        with pytest.raises(NotFound, match="No such draft"):
            _upkeep.build_dossier_upkeep(str(config.DRAFTS_DIR / "none.md"))

    def test_a_draft_with_no_dossier_is_refused(self, dossier_draft):
        with pytest.raises(NotFound, match="No dossier at .* Create one with"):
            _upkeep.build_dossier_upkeep(str(dossier_draft))

    def test_a_job_there_is_none_of_is_refused(self, draft):
        with pytest.raises(UsageRefused, match="No job called wash; the jobs are corpus, renames"):
            _upkeep.build_dossier_upkeep(str(draft), job="wash")


class TestCorpus:
    def test_with_no_ledger_it_says_so(self, draft):
        assert state(draft, "corpus") == (
            "There is no corpus to compare with. Sync it first.",
            False,
        )
        assert one(draft, "corpus")["lines"] == []

    def test_a_dossier_that_records_no_corpus_says_so(self, draft):
        seed_corpus([("sample_dt_sync_2023", "Sync", "text")])
        assert state(draft, "corpus") == (
            "The dossier does not record which corpus the draft was written from.",
            False,
        )

    def test_an_unchanged_corpus(self, draft):
        seed_renames(["old_2023"], [])
        records_the_corpus(draft)
        assert state(draft, "corpus") == (
            "The corpus has not changed since the dossier recorded it.",
            False,
        )
        assert one(draft, "corpus") == {
            "job": "corpus",
            "said": "Every paper the draft relies on is in the corpus, and its searches find no "
            "new one.",
            "found": False,
            "more": False,
            "lines": [],
            "blocked": None,
        }

    def test_a_changed_corpus_and_what_changed(self, draft):
        seed_renames(["old_2023"], [])
        records_the_corpus(draft)
        (dossier.dossier_dir(draft) / "sections.md").write_text(
            dossier._SECTIONS_TEMPLATE + "| 1. First | `old_2023`, `gone_2020` |\n",
            encoding="utf-8",
        )
        log_retrieval(draft, "search", "digital twin", 15, 1, 10)
        seed_corpus([("sample_dt_sync_2023", "Keeping true", "digital twin sync")])
        assert state(draft, "corpus") == (
            "The corpus has changed since the dossier recorded it: 1 paper then, 2 now.",
            True,
        )
        found = one(draft, "corpus")
        assert found["said"] == (
            "1 paper the draft relies on is not in the corpus. Its searches find 1 new paper."
        )
        assert found["lines"] == [
            "gone_2020 is not in the corpus. It is in: 1. First.",
            "sample_dt_sync_2023, Keeping true, is found by: digital twin.",
        ]
        assert found["found"]

    def test_a_rename_alone_is_all_it_says(self, draft):
        seed_renames(["new_2023"], [("old_2023", "new_2023", True)])
        assert one(draft, "corpus")["said"] == "1 citekey was renamed."


class TestCorpusLines:
    def test_every_kind_of_change_has_a_line(self, draft, monkeypatch):
        report = _upkeep.drift(dossier.dossier_dir(draft)).as_dict() | {
            "corpus_available": True,
            "missing": {"a_2020": [], "b_2020": ["One", "Two"]},
            "renamed": {"c_2020": {"new": "d_2021", "same_pdf": True, "sections": []}},
            "unresolved_collections": ["old/path"],
            "candidates": [
                {"citekey": "e_2021", "title": "", "queries": ["q", "r"]},
                {"citekey": "f_2021", "title": "F", "queries": ["q"]},
            ],
            "reconsider": [{"citekey": "g_2021", "title": "G", "queries": ["q"], "reason": "off"}],
        }

        class Fixed:
            def as_dict(self):
                return report

        monkeypatch.setattr(_upkeep, "drift", lambda _: Fixed())
        monkeypatch.setattr(_upkeep, "known_citekeys", lambda: set())
        found = one(draft, "corpus")
        assert found["said"] == (
            "2 papers the draft relies on are not in the corpus. 1 citekey was renamed. "
            "1 collection it searched is gone. Its searches find 2 new papers."
        )
        assert found["lines"] == [
            "a_2020 is not in the corpus.",
            "b_2020 is not in the corpus. It is in: One, Two.",
            "c_2020 is now d_2021.",
            "The collection old/path is gone, and the draft's searches name it.",
            "e_2021 is found by: q; r.",
            "f_2021, F, is found by: q.",
            "g_2021, G, was rejected (off) and is still found by: q.",
        ]


class TestRenames:
    def test_none_applies(self, draft):
        seed_renames(["old_2023"], [])
        assert state(draft, "renames") == ("No recorded rename applies to this draft.", False)

    def test_with_no_ledger_it_says_why(self, draft):
        no_corpus = "There is no corpus to compare with. Sync it first."
        assert state(draft, "renames") == (no_corpus, False)

    def test_a_dossier_file_that_is_not_text_is_named(self, draft):
        seed_renames(["old_2023"], [])
        (dossier.dossier_dir(draft) / "rejected.md").write_bytes(b"\xff\xfe")
        assert "is not UTF-8 text" in one(draft, "renames")["said"]

    def test_what_would_be_swapped(self, draft):
        seed_renames(["new_2023", "other_2023"], [("old_2023", "new_2023", False)])
        seed = [("old_2023b", "other_2023", True)]
        con = _upkeep_ledger()
        con.executemany(
            "INSERT INTO renames VALUES (?, ?, 'pdf_hash', ?, '2026-11-22')", [(*s,) for s in seed]
        )
        con.commit()
        con.close()
        assert state(draft, "renames") == ("Sync recorded 2 renames.", True)
        assert one(draft, "renames")["lines"] == [
            "old_2023 becomes new_2023. Its PDF changed, so check its quotes after.",
            "old_2023b becomes other_2023.",
        ]

    def test_a_rename_that_cannot_be_applied_gives_its_reason(self, draft):
        seed_renames([], [("old_2023", "new_2023", True)])
        assert state(draft, "renames") == ("1 recorded rename cannot be applied.", False)
        assert "new_2023 is not citable" in one(draft, "renames")["lines"][0]

    def test_a_swap_says_what_it_did(self, draft):
        seed_renames(["new_2023"], [("old_2023", "new_2023", False)])
        assert build_dossier_apply_renames(str(draft))["said"] == (
            "Renamed 1 citekey in the draft and its dossier. The PDF of new_2023 changed, so check "
            "its quotes."
        )
        assert build_dossier_apply_renames(str(draft))["said"] == (
            "No recorded rename applies to this draft."
        )

    def test_a_refused_swap_says_why(self, draft):
        seed_renames([], [("old_2023", "new_2023", True)])
        assert "is not citable" in build_dossier_apply_renames(str(draft))["said"]


def _upkeep_ledger():
    from chitragupta.core.corpus import ledger

    return ledger.connect()


class TestUnused:
    def test_nothing_to_prune(self, draft):
        assert state(draft, "unused") == ("Nothing to prune.", False)

    def test_what_would_go(self, draft):
        draft.write_text("# A\n\n## 1. First\n\n[@kept_2024]\n", encoding="utf-8")
        evidence(draft, PRUNE_EVIDENCE)
        assert state(draft, "unused") == (
            "evidence.md has notes on 1 paper the draft does not cite.",
            True,
        )
        assert one(draft, "unused")["lines"][0] == "The draft does not cite cut_2023."

    def test_a_key_left_in_sections_alone_is_not_prunable(self, draft):
        draft.write_text("# A\n\n## 1. First\n\ntext\n", encoding="utf-8")
        evidence(draft, "# Kept evidence\n")
        said, found = state(draft, "unused")
        assert said == "Nothing to prune, but the dossier names 1 paper the draft does not cite."
        assert not found
        assert "sections.md" in one(draft, "unused")["lines"][0]

    def test_a_prune_says_what_it_did(self, draft):
        draft.write_text("# A\n\n## 1. First\n\n[@kept_2024]\n", encoding="utf-8")
        evidence(draft, PRUNE_EVIDENCE)
        assert build_dossier_prune(str(draft))["said"] == (
            "evidence.md has notes on 1 paper the draft does not cite."
        )
        assert build_dossier_prune(str(draft), apply=True)["said"] == (
            "Removed the notes on 1 paper from evidence.md."
        )
        (dossier.dossier_dir(draft) / "sections.md").write_text("# Sections\n", encoding="utf-8")
        assert build_dossier_prune(str(draft), apply=True)["said"] == "Nothing to prune."

    def test_a_named_citekey_that_stays_says_why(self, draft):
        draft.write_text("# A\n\n## 1. First\n\n[@kept_2024]\n", encoding="utf-8")
        evidence(draft, PRUNE_EVIDENCE)
        assert build_dossier_prune(str(draft), ["cut_2023", "kept_2024"], apply=True)["said"] == (
            "Removed the notes on 1 paper from evidence.md. kept_2024: still cited -- not an "
            "orphan."
        )


class TestWording:
    def test_nothing_found(self, draft):
        assert state(draft, "wording") == ("No claim reads like its quote.", False)

    def test_a_claim_that_reads_like_its_quote(self, draft):
        evidence(draft, "# Kept evidence\n\n" + REWORDED_BLOCK)
        assert state(draft, "wording") == ("1 claim reads like its quote.", True)
        assert one(draft, "wording")["lines"] == [
            "talasila_realising_2024: the claim reads like its quote. Read again whether it is "
            "your own reading."
        ]

    def test_which_quote_of_several_and_what_no_one_reads(self, draft):
        repeated = REWORDED_BLOCK + "- quote: another one entirely\n- claim: again\n"
        evidence(draft, "# Kept evidence\n\n" + repeated + "\n" + REWORDED_BLOCK)
        assert state(draft, "wording") == (
            "1 claim reads like its quote. 2 things in evidence.md are never read.",
            True,
        )
        assert one(draft, "wording")["lines"] == [
            "talasila_realising_2024 has 2 blocks, and only the first is read. Merge them.",
            "talasila_realising_2024 has 2 claim: lines, and only the first is read. Merge them.",
            "talasila_realising_2024: the claim reads like its quote 1 of 2. Read again whether "
            "it is your own reading.",
        ]


class TestAcronyms:
    @pytest.fixture(autouse=True)
    def vocabulary(self, isolated_config, monkeypatch):
        monkeypatch.setattr(acronyms, "load_vocabulary", lambda: {})
        monkeypatch.setattr(config, "ACRONYMS_PATH", config.ACRONYMS_DEFAULT_PATH)

    def test_none_is_new(self, draft):
        assert state(draft, "acronyms") == ("No new acronym to suggest.", False)

    def test_what_is_new_and_no_file_to_add_it_to(self, draft):
        write_glossary(draft, "- **DTaaS** -- Digital Twin as a Service.")
        assert state(draft, "acronyms") == ("1 acronym is not in your vocabulary yet.", True)
        found = one(draft, "acronyms")
        assert found["lines"] == ["DTaaS: Digital Twin as a Service."]
        assert found["blocked"] == (
            "[style].acronyms is not set in config.toml, so you have no acronyms file to add to."
        )

    def test_with_a_file_they_can_be_added(self, draft, monkeypatch):
        monkeypatch.setattr(config, "ACRONYMS_PATH", config.CONTENT_DIR / "acronyms.toml")
        write_glossary(draft, "- **DTaaS** -- Digital Twin as a Service.")
        assert one(draft, "acronyms")["blocked"] is None
        assert build_dossier_acronyms_suggest(str(draft))["said"] == (
            "1 acronym is not in your vocabulary yet."
        )
        written = build_dossier_acronyms_suggest(str(draft), apply=True)
        assert written["said"] == "Added 1 acronym to your acronyms file."

    def test_an_apply_with_no_file_says_so(self, draft):
        assert "is not set" in build_dossier_acronyms_suggest(str(draft), apply=True)["said"]
