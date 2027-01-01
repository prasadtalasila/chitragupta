import pytest

from chitragupta.core.profile._mistake import Mistake
from chitragupta.core.profile._shape import Shape
from chitragupta.core.profile._technique import GENRES, Alias, Strain, Technique
from chitragupta.core.profile.catalogue import Catalogue
from scripts import render_repertoire


def technique(id, **changed):
    given = {
        "id": id,
        "name": f"Name {id}",
        "does": f"Do {id}",
        "check": f"See {id}",
        "tier": "sensor",
        "reader": "any",
        "needs": "nothing",
        "rules": (),
        "rules_note": "",
        "strains": (),
        "fit": dict.fromkeys(GENRES, "may"),
        "because": "",
    }
    return Technique(**(given | changed))


def catalogue(*techniques):
    held = {each.id: each for each in (technique("CA1"), technique("EG1"), *techniques)}
    return Catalogue(
        techniques=held,
        aliases={"SA3": Alias("SA3", "A case first", "EG1")},
        shapes={
            "CS1": Shape(
                "CS1",
                "The climb",
                "Raise a need. Announce the route. Give the simplest version. Name what it cannot do.",
                ("CA1", "EG1", "SA3"),
                "a design has to be justified, and its parts make sense only as answers to faults",
                "It is slow.",
                {},
            ),
            "CS2": Shape("CS2", "The frame", "Open.", ("CS1",), "w", "It is dull.", {}),
        },
        mistakes={"PF20": Mistake("PF20", "No limit", "Each one", "None", "sensor", "Nothing")},
        pages={
            "arcs": tuple(id for id in (*held, "SA3") if id != "EG1"),
            "examples": ("EG1",),
        },
        rules={},
    )


def block(kind, prefix, held=None, page="arcs"):
    text = f"<!-- catalogue: {kind} {prefix} -->\nold\n<!-- end catalogue -->\n"
    found = render_repertoire.rendered(held or catalogue(), page, text)
    start, end = f"<!-- catalogue: {kind} {prefix} -->\n\n", "\n\n<!-- end catalogue -->\n"
    assert found.startswith(start)
    assert found.endswith(end)
    return found[len(start) : -len(end)].splitlines()


def rules_cell(**changed):
    held = catalogue(technique("CA2", **changed))
    return block("rules", "CA", held)[-1].split(" | ")[2]


def test_a_block_of_techniques():
    assert block("techniques", "CA") == [
        "| ID | Technique | How to check it |",
        "| --- | --- | --- |",
        '| <a id="ca1"></a>CA1 | **Name CA1.** Do CA1 | See CA1 |',
    ]


def test_an_alias_points_to_the_page_that_defines_it():
    assert block("techniques", "SA")[-1] == (
        '| <a id="sa3"></a>SA3 | **A case first.** As a beat of a section; defined as '
        "[EG1](examples.md#eg1) | See [EG1](examples.md#eg1) |"
    )


@pytest.mark.parametrize("kind", ["rules", "genres"])
def test_an_alias_has_no_row_in_the_other_tables(kind):
    assert len(block(kind, "SA")) == 2


def test_a_block_of_rules():
    assert block("rules", "CA") == [
        "| ID | Technique | Project rules | Check tier | Reader effect | Needs the author |",
        "| --- | --- | --- | --- | --- | --- |",
        "| CA1 | Name CA1 | none | sensor | any | nothing |",
    ]


@pytest.mark.parametrize(
    ("changed", "said"),
    [
        ({"rules": ("T5", "T13")}, "T5, T13"),
        ({"rules_note": "nearest T16"}, "none (nearest T16)"),
        ({"strains": (Strain("T18", ""),)}, "none; strains T18"),
        (
            {"rules": ("§3",), "strains": (Strain("§4.25", "it opens badly"),)},
            "§3; strains §4.25 if it opens badly",
        ),
        (
            {"rules": ("§4.15",), "strains": (Strain("§4.15", "no reader holds it"),)},
            "§4.15; strains it if no reader holds it",
        ),
    ],
)
def test_the_rules_cell_says_what_supports_and_what_is_strained(changed, said):
    assert rules_cell(**changed) == said


def test_a_block_of_genres():
    fit = dict.fromkeys(GENRES, "may") | {"survey": "must not", "textbook-chapter": "must"}
    held = catalogue(technique("CA2", fit=fit, because="survey file: no advocacy"))
    assert block("genres", "CA", held) == [
        "| ID | Survey | Thesis chapter | Textbook chapter | Tutorial | Deep-research report "
        '| Digest | Rule behind each "must" and "must not" |',
        "| --- | :---: | :---: | :---: | :---: | :---: | :---: | --- |",
        "| CA1 | may | may | may | may | may | may | no rule speaks |",
        "| CA2 | must not | may | must | may | may | may | survey file: no advocacy |",
    ]


def test_a_block_of_shapes_wraps_and_links_to_other_pages_only():
    assert block("shapes", "CS") == [
        '<a id="cs1"></a>**CS1, The climb.** Raise a need. Announce the route. Give the',
        "simplest version. Name what it cannot do.",
        "",
        "- **In IDs:** CA1, then [EG1](examples.md#eg1), then SA3.",
        "- **Use it when** a design has to be justified, and its parts make sense only as",
        "  answers to faults.",
        "- **It costs:** It is slow.",
        "",
        '<a id="cs2"></a>**CS2, The frame.** Open.',
        "",
        "- **In IDs:** CS1.",
        "- **Use it when** w.",
        "- **It costs:** It is dull.",
    ]


def test_a_block_of_mistakes():
    assert block("mistakes", "PF", page="pitfalls-and-fallacies") == [
        '| ID | Check | What is compared | "Unmet" means | Tier | What chitragupta checks today |',
        "| --- | --- | --- | --- | --- | --- |",
        '| <a id="pf20"></a>PF20 | No limit | Each one | None | sensor | Nothing |',
    ]


def test_a_bar_in_a_value_does_not_split_its_cell():
    held = catalogue(technique("CA2", check="a | b"))
    assert block("techniques", "CA", held)[-1].endswith("| a \\| b |")


def test_text_outside_a_block_is_unchanged():
    text = (
        "# Title\n\n| CA1 | mine |\n\n<!-- catalogue: rules CA -->\n<!-- end catalogue -->\n\nEnd\n"
    )
    found = render_repertoire.rendered(catalogue(), "arcs", text)
    assert found.startswith("# Title\n\n| CA1 | mine |\n\n<!-- catalogue: rules CA -->\n\n| ID ")
    assert found.endswith("nothing |\n\n<!-- end catalogue -->\n\nEnd\n")


@pytest.mark.parametrize(
    "text",
    [
        "<!-- catalogue: poems CA -->\n<!-- end catalogue -->\n",
        "<!-- catalogue: rules ZZ -->\n<!-- end catalogue -->\n",
        "<!-- catalogue: rules CA -->\nno end\n",
        "<!-- catalogue: rules CA -->\n<!-- catalogue: rules CA -->\n<!-- end catalogue -->\n",
        "<!-- end catalogue -->\n",
    ],
)
def test_a_broken_block_stops_and_names_the_page(text):
    with pytest.raises(SystemExit, match=r"arcs\.md"):
        render_repertoire.rendered(catalogue(), "arcs", text)


@pytest.fixture
def page(tmp_path, monkeypatch):
    path = tmp_path / "arcs.md"
    path.write_text("<!-- catalogue: rules CA -->\n<!-- end catalogue -->\n", encoding="utf-8")
    monkeypatch.setattr(render_repertoire, "PAGES", tmp_path)
    monkeypatch.setattr(render_repertoire, "load", catalogue)
    return path


def test_check_names_a_stale_page_and_writes_nothing(page, capsys):
    before = page.read_bytes()
    assert render_repertoire.main(["--check"]) == 1
    assert "arcs.md" in capsys.readouterr().out
    assert page.read_bytes() == before


def test_a_run_writes_the_page_and_a_check_then_passes(page, capsys):
    assert render_repertoire.main([]) == 0
    assert "| CA1 | Name CA1 |" in page.read_text(encoding="utf-8")
    assert "arcs.md" in capsys.readouterr().out
    assert render_repertoire.main(["--check"]) == 0
    assert capsys.readouterr().out == ""
