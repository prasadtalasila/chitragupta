import pytest

from chitragupta.core.draft import citation_gate
from chitragupta.core.draft import registry
from tests.kits.book import accept_unit as accept, MODEL_GLOSSARY, MODEL_UNIT, REGISTRY_SPEC


BOOK_SPEC = REGISTRY_SPEC


@pytest.fixture
def book(signed_book):
    return signed_book


def xref_findings(book):
    return [text for kind, text in registry.findings(registry.build(book)) if kind == "xref"]


def test_a_term_is_read_from_the_units_glossary(book):
    accept(book, "ch-model", MODEL_UNIT, glossary=MODEL_GLOSSARY)
    (row,) = registry.build(book)["terms"]
    assert (row["term"], row["unit"]) == ("digital twin", "ch-model")
    assert row["definition"] == "a model paired with a live data link"


def test_a_definition_bullet_in_the_prose_is_not_a_term(book):
    accept(book, "ch-model", "- **digital twin** -- a model plus a live link\n", glossary="")
    assert registry.build(book)["terms"] == []


def test_a_bullet_that_is_only_a_symbol_is_no_term_and_a_finding(book):
    accept(book, "ch-model", MODEL_UNIT, glossary="- **`x_t`** -- the state at time t")
    built = registry.build(book)
    assert built["terms"] == []
    assert any(kind == "glossary" and "math.md" in text for kind, text in registry.findings(built))


def test_a_symbol_is_read_from_math_md_and_linked_to_its_term(book):
    accept(
        book,
        "ch-model",
        MODEL_UNIT,
        glossary="- **Baseline** -- the present value",
        math={"M_0": "M_0"},
        symbols=[("M_0", "**Baseline**")],
    )
    (row,) = registry.build(book)["symbols"]
    assert (row["symbol"], row["kind"], row["text"], row["unit"]) == (
        "M_0",
        "link",
        "Baseline",
        "ch-model",
    )
    assert (row["key"], row["label"]) == ("baseline|", "Baseline")


def test_a_claim_is_a_sentence_that_cites_something():
    found = registry.claims("Twins pair models with links [@smith_2024]. This does not.\n")
    assert len(found) == 1
    assert found[0][1] == ["smith_2024"]


def test_a_tex_unit_is_read_with_latex_rules(tmp_path):
    (tmp_path / "ch-x.tex").write_text(
        "The `digital twin' view \\citep{smith_2024} is `neat'.\n", encoding="utf-8"
    )
    built = {"terms": [], "claims": [], "xrefs": [], "glossary": [], "no_glossary": []}
    registry._read_unit(tmp_path, "ch-x", built, {})
    assert [claim["citekeys"] for claim in built["claims"]] == [["smith_2024"]]


def test_a_rendered_reference_list_is_not_a_register_of_claims():
    text = (
        "A real claim [@smith_2024].\n\n## References\n\n[1] Smith, J. Something [@smith_2024].\n"
    )
    assert [claim for claim, _ in registry.claims(text)] == ["A real claim [@smith_2024]."]


def test_a_cross_reference_is_read_in_both_markdown_and_latex():
    assert registry.references("See [it](#ch-data).\n") == ["ch-data"]
    assert registry.references("See \\cref{ch-data} and \\ref{fig-one}.\n") == [
        "ch-data",
        "fig-one",
    ]


REFERENCES = (
    *("ref", "eqref", "pageref", "nameref", "autoref", "autopageref", "cref", "Cref"),
    *("cpageref", "Cpageref", "labelcref", "namecref", "nameCref"),
)


@pytest.mark.parametrize("star", ["", "*"])
@pytest.mark.parametrize("command", REFERENCES)
def test_every_latex_reference_command_is_read(command, star):
    assert registry.references(f"See \\{command}{star}{{eq:a}}.\n") == ["eq:a"]


def test_a_list_of_labels_is_read_as_its_labels():
    assert registry.references("See \\cref{ch-a, ch-b,}.\n") == ["ch-a", "ch-b"]


@pytest.mark.parametrize("text", ["\\href{eq:a}{x}", "\\hyperref{eq:a}", "\\xref{eq:a}"])
def test_another_command_is_no_reference(text):
    assert registry.references(text) == []


def test_a_cross_reference_is_never_readable_as_a_citekey():
    text = "See [the data half](#ch-data) and \\cref{ch-model}.\n"
    assert citation_gate.extract_citekeys(text) == []
    assert registry.references(text) == ["ch-data", "ch-model"]


def test_a_unit_may_define_its_own_anchor_for_others_to_reference():
    assert registry.labels("A figure {#fig-one}\n\n\\label{tab-two}\n") == {"fig-one", "tab-two"}


def test_a_label_shown_in_fenced_code_is_no_definition(book):
    accept(book, "ch-model", "```markdown\n## Setup {#sec-setup}\n\\label{fig:shown}\n```\n")
    accept(book, "ch-data", "A figure {#sec-setup}\n")
    assert label_findings(book) == []
    assert "fig:shown" not in registry.build(book)["anchors"]


def test_a_link_shown_in_code_is_no_reference(book):
    accept(book, "ch-model", "Write `[x](#sec-other)` or\n\n```\nSee \\cref{sec-gone}.\n```\n")
    assert xref_findings(book) == []


def test_a_label_in_a_tex_units_verbatim_is_no_definition(book):
    accept(book, "ch-model", "{#fig:loop}\n")
    path = book / "ch-data.tex"
    path.write_text(
        "\\chapter{Data}\n\\begin{verbatim}\n\\label{fig:loop}\n\\end{verbatim}\n",
        encoding="utf-8",
    )
    built = registry.build(book, frozenset({"ch-data"}))
    assert registry.label_findings(built) == []


def test_a_raw_latex_block_still_defines_its_label(book):
    accept(book, "ch-model", "```{=latex}\n\\label{fig:raw}\n```\n")
    assert registry.build(book)["labels"]["fig:raw"] == ["ch-model"]


def test_a_dangling_equation_reference_is_found_and_a_listed_label_resolves(book):
    accept(book, "ch-model", "\\label{eq:a} \\cref{ch-data, eq:a} \\eqref{eq:gone}\n")
    assert xref_findings(book) == [
        "ch-model points at `eq:gone`, which no unit or outline entry defines"
    ]


def test_the_registries_are_built_from_accepted_units_only(book):
    accept(book, "ch-model", MODEL_UNIT, glossary=MODEL_GLOSSARY)
    (book / "ch-data.md").write_text("Unaccepted prose.\n", encoding="utf-8")
    built = registry.build(book)
    assert built["accepted"] == ["ch-model"]
    assert built["skipped"] == ["ch-data"]
    assert built["terms"][0]["term"] == "digital twin"
    assert built["claims"][0]["citekeys"] == ["smith_example_2024"]


def test_a_term_defined_in_two_units_is_a_finding(book):
    accept(book, "ch-model", MODEL_UNIT, glossary=MODEL_GLOSSARY)
    accept(book, "ch-data", "", glossary="- **Digital twin (DT)** -- something else entirely")
    findings = registry.findings(registry.build(book))
    assert ("term", "`digital twin` is defined more than once: ch-data, ch-model") in findings


def test_a_term_defined_twice_in_one_unit_is_a_finding(book):
    accept(
        book,
        "ch-model",
        MODEL_UNIT,
        glossary="- **Solver** -- one thing\n- **Solver** -- another",
    )
    findings = registry.findings(registry.build(book))
    assert ("term", "`Solver` is defined more than once: ch-model (2x)") in findings


def test_a_symbol_naming_two_terms_in_two_units_is_a_finding(book):
    accept(
        book,
        "ch-model",
        MODEL_UNIT,
        glossary="- **Gain** -- the controller's gain",
        math={"k": "k"},
        symbols=[("k", "**Gain**")],
    )
    accept(book, "ch-data", "", glossary="", math={"k": "k"}, symbols=[("k", "rate constant")])
    findings = registry.findings(registry.build(book))
    assert (
        "notation",
        "`k` names different things: Gain (ch-model); rate constant (ch-data)",
    ) in findings


def test_one_symbol_with_one_meaning_in_two_units_is_not_a_finding(book):
    accept(book, "ch-model", MODEL_UNIT, glossary="- **Real-time factor** (`RTF`) -- a ratio")
    accept(book, "ch-data", "", glossary="- **real-time factor** (`RTF`) -- a ratio")
    findings = registry.findings(registry.build(book))
    assert not [text for kind, text in findings if kind == "notation"]


def test_a_symbol_typeset_two_ways_is_a_finding(book):
    glossary = "- **Target moisture** -- the target"
    meaning = [("m_t", "**Target moisture**")]
    accept(book, "ch-model", MODEL_UNIT, glossary, {"m_t": r"m_\mathrm{t}"}, meaning)
    accept(book, "ch-data", "", glossary, {"m_t": "m_t"}, [("m_t", "see ch-model")])
    findings = registry.findings(registry.build(book))
    assert any(kind == "notation" and "typeset differently" in text for kind, text in findings)


def test_an_off_format_glossary_bullet_is_a_finding(book):
    accept(book, "ch-model", MODEL_UNIT, glossary="- **Residual**: the difference")
    (finding,) = registry.findings(registry.build(book))
    assert finding[0] == "glossary"
    assert "ch-model scope.md:" in finding[1] and "**Residual**:" in finding[1]


def test_a_unit_with_no_glossary_is_a_finding(book):
    accept(book, "ch-model", MODEL_UNIT)
    assert ("glossary", "ch-model has no ## Glossary in scope.md") in registry.findings(
        registry.build(book)
    )


def test_the_same_claim_made_in_two_units_is_a_finding(book):
    accept(book, "ch-model", MODEL_UNIT)
    accept(book, "ch-data", "A twin pairs a model with a link [@smith_example_2024].\n")
    kinds = [kind for kind, _ in registry.findings(registry.build(book))]
    assert "claim" in kinds


def test_a_claim_is_matched_regardless_of_case_and_spacing(book):
    accept(book, "ch-model", MODEL_UNIT)
    accept(book, "ch-data", "A  TWIN pairs a model  with a link [@smith_example_2024]!\n")
    assert "claim" in [kind for kind, _ in registry.findings(registry.build(book))]


def test_a_cross_reference_to_a_unit_the_outline_holds_resolves(book):
    accept(book, "ch-model", MODEL_UNIT)
    assert xref_findings(book) == []


def test_a_cross_reference_to_a_chapter_resolves(book):
    accept(book, "ch-model", "As \\cref{ch-data} sets out.\n")
    assert xref_findings(book) == []


def test_a_cross_reference_to_nothing_is_a_finding(book):
    accept(book, "ch-model", "See [the missing half](#sec-nowhere).\n")
    findings = registry.findings(registry.build(book))
    assert any(kind == "xref" and "sec-nowhere" in text for kind, text in findings)


def test_a_cross_reference_to_an_anchor_another_unit_defines_resolves(book):
    accept(book, "ch-model", "See \\cref{fig-one}.\n")
    accept(book, "ch-data", "The figure {#fig-one}\n")
    assert xref_findings(book) == []


def label_findings(book):
    return [text for kind, text in registry.findings(registry.build(book)) if kind == "label"]


def test_a_label_defined_in_two_units_is_a_finding_naming_both(book):
    accept(book, "ch-model", "A figure {#fig:loop}\n")
    accept(book, "ch-data", "Another figure \\label{fig:loop}\n")
    assert label_findings(book) == ["`fig:loop` is defined in ch-model and ch-data"]


def test_a_label_defined_in_three_units_names_every_one():
    built = {"labels": {"fig:loop": ["ch-a", "ch-b", "ch-c"], "fig:one": ["ch-a"]}}
    assert registry.label_findings(built) == [
        ("label", "`fig:loop` is defined in ch-a, ch-b and ch-c")
    ]


def test_a_label_defined_twice_in_one_unit_is_not_a_finding(book):
    accept(book, "ch-model", "One {#fig:loop} and again {#fig:loop}\n")
    assert label_findings(book) == []


def test_distinct_labels_in_different_units_are_no_finding(book):
    accept(book, "ch-model", "A figure {#fig:loop}\n")
    accept(book, "ch-data", "Another {#fig:other}\n")
    assert label_findings(book) == []


def test_a_clash_is_still_one_resolving_anchor(book):
    accept(book, "ch-model", "See [it](#fig:loop) and {#fig:loop}\n")
    accept(book, "ch-data", "A {#fig:loop}\n")
    assert xref_findings(book) == []
    assert registry.build(book)["anchors"].count("fig:loop") == 1


def test_a_unit_assumed_accepted_is_read_though_it_is_not(book):
    accept(book, "ch-model", "A figure {#fig:loop}\n")
    (book / "ch-data.md").write_text("Another {#fig:loop}\n", encoding="utf-8")
    assert label_findings(book) == []
    built = registry.build(book, frozenset({"ch-data"}))
    assert built["accepted"] == ["ch-model", "ch-data"]
    assert registry.label_findings(built) == [
        ("label", "`fig:loop` is defined in ch-model and ch-data")
    ]
