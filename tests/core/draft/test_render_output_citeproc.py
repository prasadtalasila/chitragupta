import unicodedata

import pytest
from chitragupta.core.draft import render_output
from chitragupta.core.draft.render_output._citeproc import _UNSAFE_CONTROL_RE, without_references

_WRITTEN_AS_IS = [
    "5 µm", "10 m²", "H₂O", "½", "Brand™", "Phase Ⅳ", "Step ①",
    "the 𝑡 statistic", "Planck ℎ", "R² = 0.94", "10\u00a0kg", "wait…", "ﬁle",
]  # fmt: skip


class TestSwapManualRefsForCiteproc:
    def test_keeps_the_heading_and_swaps_the_entries_for_the_anchor(self):
        text = "# Title\n\nA claim [@k].\n\n## References\n\n[1] A Paper, 2024. `k`\n"
        assert render_output._swap_manual_refs_for_citeproc(text) == (
            "# Title\n\nA claim [@k].\n\n## References\n\n::: {#refs}\n:::\n"
        )

    def test_preserves_a_draft_s_own_numbered_heading(self):
        text = "A claim [@k].\n\n## 6. References\n\n[1] A Paper, 2024. `k`\n"
        assert "## 6. References" in render_output._swap_manual_refs_for_citeproc(text)

    def test_swaps_a_bibliography_heading_and_keeps_its_text(self):
        text = "A claim [@k].\n\n## Bibliography\n\n[1] A Paper, 2024. `k`\n"
        assert render_output._swap_manual_refs_for_citeproc(text) == (
            "A claim [@k].\n\n## Bibliography\n\n::: {#refs}\n:::\n"
        )

    def test_preserves_the_heading_level(self):
        text = "A claim [@k].\n\n#### References\n\n[1] A Paper, 2024. `k`\n"
        assert "#### References" in render_output._swap_manual_refs_for_citeproc(text)

    def test_handles_a_heading_on_the_final_line_without_a_newline(self):
        text = "A claim [@k].\n\n## References"
        out = render_output._swap_manual_refs_for_citeproc(text)
        assert out.endswith("## References\n\n::: {#refs}\n:::\n")

    @pytest.mark.parametrize("underline", ["==========", "---"])
    def test_a_setext_heading_keeps_its_underline(self, underline):
        text = f"A claim [@k].\n\nReferences\n{underline}\n\n[1] A Paper, 2024. `k`\n"
        assert render_output._swap_manual_refs_for_citeproc(text) == (
            f"A claim [@k].\n\nReferences\n{underline}\n\n::: {{#refs}}\n:::\n"
        )

    def test_leaves_a_draft_without_one_alone(self):
        text = "# Title\n\nA claim [@k].\n"
        assert render_output._swap_manual_refs_for_citeproc(text) == text

    def test_leaves_a_latex_fragment_alone(self):
        text = "A claim \\citep{k}.\n\n\\section{References}\n"
        assert render_output._swap_manual_refs_for_citeproc(text) == text

    def test_content_after_references_survives_in_the_pandoc_copy(self):
        text = (
            "A claim [@k].\n\n"
            "## References\n\n[1] A Paper, 2024. `k`\n\n"
            "## Acknowledgments\n\nThanks to everyone.\n"
        )
        out = render_output._swap_manual_refs_for_citeproc(text)
        assert "## Acknowledgments" in out
        assert "Thanks to everyone." in out
        assert out.index("::: {#refs}") < out.index("## Acknowledgments")


class TestAliasFor:
    def test_replaces_double_hyphen(self):
        assert (
            render_output._alias_for("zech_digital-twins-as--service_2024")
            == "zech_digital-twins-as-x2d-service_2024"
        )

    @pytest.mark.parametrize(
        "citekey",
        [
            "zech_digital-twins-as--service_2024",
            "tygesen_state---art_2019",
            "a----b",
        ],
    )
    def test_alias_never_leaves_a_double_hyphen_behind(self, citekey):
        assert "--" not in render_output._alias_for(citekey)

    def test_no_double_hyphen_unchanged_value(self):
        assert render_output._alias_for("plain_key_2024") == "plain_key_2024"


class TestSanitizeForLatex:
    def test_a_nul_byte_is_stripped(self):
        assert render_output._sanitize_for_latex("been outlined in ISO 23,247 \x00") == (
            "been outlined in ISO 23,247 "
        )

    def test_other_c0_controls_are_stripped_but_whitespace_is_kept(self):
        assert render_output._sanitize_for_latex("a\x01b\tc\nd\re") == "ab\tc\nd\re"

    def test_ordinary_unicode_is_left_alone(self):
        text = "an em—dash, café, and an arrow →"
        assert render_output._sanitize_for_latex(text) == text

    def test_idempotent_on_already_clean_text(self):
        text = "Nothing unusual here.\n"
        assert render_output._sanitize_for_latex(text) == text

    @pytest.mark.parametrize("text", _WRITTEN_AS_IS)
    def test_a_character_948_found_rewritten_is_left_as_written(self, text):
        assert render_output._sanitize_for_latex(text) == text

    def test_a_decomposed_accent_is_joined(self):
        assert render_output._sanitize_for_latex("cafe\u0301") == "caf\u00e9"

    def test_no_other_code_point_is_changed(self):
        changed = [
            f"U+{cp:04X}"
            for cp in range(0x110000)
            if not 0xD800 <= cp <= 0xDFFF
            and unicodedata.category(chr(cp)) != "Cn"
            and not _UNSAFE_CONTROL_RE.match(chr(cp))
            and unicodedata.is_normalized("NFC", chr(cp))
            and render_output._sanitize_for_latex(chr(cp)) != chr(cp)
        ]
        assert changed == []


class TestSafeRenderInputs:
    def test_no_bad_keys_returns_original_paths(self, tmp_path):
        md = tmp_path / "in.md"
        md.write_text("Citing [@smith_2024].\n")
        bib = tmp_path / "bibliography.bib"
        bib.write_text("@article{smith_2024,\n  title={T},\n}\n")

        safe_md, safe_bib = render_output._safe_render_inputs(md, bib, tmp_path / "tmp")
        assert safe_md == md
        assert safe_bib == bib

    def test_a_nul_byte_in_the_draft_is_sanitized_in_the_safe_copy(self, tmp_path):
        md = tmp_path / "in.md"
        md.write_text("Quoting ISO 23,247 \x00 verbatim.\n")
        bib = tmp_path / "bibliography.bib"
        bib.write_text("")
        tmp_dir = tmp_path / "tmp"
        tmp_dir.mkdir()

        safe_md, _ = render_output._safe_render_inputs(md, bib, tmp_dir)
        assert safe_md != md
        assert "\x00" not in safe_md.read_text()
        assert "\x00" in md.read_text()

    def test_double_hyphen_key_gets_aliased_in_both_files(self, tmp_path):
        md = tmp_path / "in.md"
        md.write_text("Citing [@zech_digital-twins-as--service_2024] here.\n")
        bib = tmp_path / "bibliography.bib"
        bib.write_text(
            "@article{zech_digital-twins-as--service_2024,\n  title={T},\n}\n"
            "@article{zech_digital-twins-as--service_2024-1,\n  title={T2},\n}\n"
        )
        tmp_dir = tmp_path / "tmp"
        tmp_dir.mkdir()

        safe_md, safe_bib = render_output._safe_render_inputs(md, bib, tmp_dir)
        assert safe_md != md
        assert safe_bib != bib

        md_text = safe_md.read_text()
        assert "zech_digital-twins-as-x2d-service_2024" in md_text
        assert "--service" not in md_text

        bib_text = safe_bib.read_text()
        assert "@article{zech_digital-twins-as-x2d-service_2024," in bib_text
        assert "@article{zech_digital-twins-as--service_2024-1," in bib_text

    def test_a_double_hyphen_key_in_code_is_left_as_written(self, tmp_path):
        key = "zech_digital-twins-as--service_2024"
        md = tmp_path / "in.md"
        md.write_text(
            f"Citing [@{key}] here; the key is `@{key}` in code.\n\n```\n[@{key}]\n```\n",
            encoding="utf-8",
        )
        bib = tmp_path / "bibliography.bib"
        bib.write_text(f"@article{{{key},\n  title={{T}},\n}}\n", encoding="utf-8")
        tmp_dir = tmp_path / "tmp"
        tmp_dir.mkdir()

        safe_md, _ = render_output._safe_render_inputs(md, bib, tmp_dir)

        alias = "zech_digital-twins-as-x2d-service_2024"
        assert safe_md.read_text(encoding="utf-8") == (
            f"Citing [@{alias}] here; the key is `@{key}` in code.\n\n```\n[@{key}]\n```\n"
        )

    def test_a_double_hyphen_key_shown_only_in_code_changes_neither_file(self, tmp_path):
        key = "zech_digital-twins-as--service_2024"
        md = tmp_path / "in.md"
        md.write_text(f"The key is `@{key}` in code.\n", encoding="utf-8")
        bib = tmp_path / "bibliography.bib"
        bib.write_text(f"@article{{{key},\n  title={{T}},\n}}\n", encoding="utf-8")
        tmp_dir = tmp_path / "tmp"
        tmp_dir.mkdir()

        assert render_output._safe_render_inputs(md, bib, tmp_dir) == (md, bib)

    def test_a_suppressed_author_citation_of_a_double_hyphen_key_is_aliased(self, tmp_path):
        key = "zech_digital-twins-as--service_2024"
        md = tmp_path / "in.md"
        md.write_text(f"Zech says so [-@{key}].\n", encoding="utf-8")
        bib = tmp_path / "bibliography.bib"
        bib.write_text(f"@article{{{key},\n  title={{T}},\n}}\n", encoding="utf-8")
        tmp_dir = tmp_path / "tmp"
        tmp_dir.mkdir()

        safe_md, _ = render_output._safe_render_inputs(md, bib, tmp_dir)

        assert safe_md.read_text(encoding="utf-8") == (
            "Zech says so [-@zech_digital-twins-as-x2d-service_2024].\n"
        )

    def test_a_bib_header_with_spaces_around_the_key_is_aliased(self, tmp_path):
        key = "zech_digital-twins-as--service_2024"
        md = tmp_path / "in.md"
        md.write_text(f"Citing [@{key}] here.\n", encoding="utf-8")
        bib = tmp_path / "bibliography.bib"
        bib.write_text(f"@article{{ {key} ,\n  title={{T}},\n}}\n", encoding="utf-8")
        tmp_dir = tmp_path / "tmp"
        tmp_dir.mkdir()

        _, safe_bib = render_output._safe_render_inputs(md, bib, tmp_dir)

        assert "zech_digital-twins-as-x2d-service_2024" in safe_bib.read_text(encoding="utf-8")
        assert "--service" not in safe_bib.read_text(encoding="utf-8")


class TestDeferringCitationsToTheConsumingDocument:
    def test_the_references_section_goes_entirely_heading_and_all(self):
        text = "Body [@smith_2024].\n\n## References\n\n[1] Smith. `smith_2024`\n"

        out = render_output._citeproc.drop_manual_refs(text)

        assert "## References" not in out
        assert "[1] Smith" not in out
        assert "Body [@smith_2024]." in out

    def test_a_section_after_references_survives(self):
        text = "Body.\n\n## References\n\n[1] Smith. `smith_2024`\n\n## Appendix\n\nKeep me.\n"

        out = render_output._citeproc.drop_manual_refs(text)

        assert "## Appendix" in out and "Keep me." in out
        assert "[1] Smith" not in out

    def test_a_draft_with_no_references_section_is_unchanged(self):
        text = "Body [@smith_2024].\n\n## Method\n\nProse.\n"

        assert render_output._citeproc.drop_manual_refs(text) == text

    def test_every_double_hyphen_key_in_the_bib_is_aliased_not_just_one_drafts(self):
        bib = (
            "@article{tygesen_state---art_2019, title={A}}\n"
            "@book{lim_state--art_2020, title={B}}\n"
            "@misc{plain_2021, title={C}}\n"
        )

        out = render_output._citeproc.aliased_bib_text(bib)

        assert "@article{tygesen_state-x2d-x2d-art_2019," in out
        assert "@book{lim_state-x2d-art_2020," in out
        assert "@misc{plain_2021," in out, "a key with no -- is left exactly as it was"

    def test_a_spaced_header_in_the_books_bib_is_aliased_too(self):
        out = render_output._citeproc.aliased_bib_text(
            "@book{ lim_state--art_2020 ,\n  title={B}}\n@misc{plain_2021 , title={C}}\n"
        )

        assert "lim_state-x2d-art_2020" in out and "--" not in out
        assert "@misc{plain_2021 ," in out

    def test_aliasing_a_bib_with_no_bad_key_changes_nothing(self):
        bib = "@article{smith_2024, title={A}}\n"

        assert render_output._citeproc.aliased_bib_text(bib) == bib

    def test_substituted_drops_the_references_section_for_a_fragment_only(self, tmp_path):
        draft = tmp_path / "unit.md"
        text = "Body [@a_2024].\n\n## References\n\n[1] A. `a_2024`\n"
        draft.write_text(text, encoding="utf-8")

        assert "## References" in render_output._substituted(text, draft, "tex", {})
        assert "## References" not in render_output._substituted(text, draft, "tex", {}, True)

    def test_substituted_drops_the_references_section_for_deferred_citations(self, tmp_path):
        draft = tmp_path / "unit.md"
        text = (
            "# Chapter 1: Twins\n\nBody [@sample_dt_overview_2024].\n\n"
            "## References\n\n[1] Overview. `sample_dt_overview_2024`\n"
        )
        draft.write_text(text, encoding="utf-8")

        out = render_output._substituted(text, draft, "tex", {}, defer_citations=True)

        assert "## References" not in out
        assert "# Chapter 1: Twins" in out


class TestWithoutReferences:
    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            (
                "---\ntitle: T\nreferences:\n- id: KEY\n  title: X\n"
                "bibliography: a.bib\nlang: en\n---\n\nBody.\n",
                "---\ntitle: T\nlang: en\n---\n\nBody.\n",
            ),
            ("---\nreferences:\n  - id: KEY\n\n  - id: KEY2\n...\n\nBody.\n", "Body.\n"),
            ("---\nbibliography: [a.bib, b.bib]\n---\n# H\n", "# H\n"),
            ("# H\n\n---\ntitle: T\nreferences: []\n---\n", "# H\n\n---\ntitle: T\n---\n"),
            ("---\ntitle: T\n---\n\nBody.\n", "---\ntitle: T\n---\n\nBody.\n"),
            (
                "```yaml\n---\nreferences:\n- id: x\n---\n```\n",
                "```yaml\n---\nreferences:\n- id: x\n---\n```\n",
            ),
            (
                "Title\n---\nreferences: see below.\n\n---\n",
                "Title\n---\nreferences: see below.\n\n---\n",
            ),
        ],
    )
    def test_only_the_two_keys_leave_the_metadata(self, text, expected):
        assert without_references(text) == expected
