import shlex
from pathlib import Path

from chitragupta.core import overlap, results
from chitragupta.core.corpus import sync
from chitragupta.core.corpus.enrich import run as enrich
from chitragupta.core.draft.dossier.archive.backups import BACKUPS
from chitragupta.core.draft.dossier._declare_author import DECLARE_AUTHOR
from chitragupta.core.draft.render import RENDER
from chitragupta.core.invocation import Flag, Invocation, Option, Positional
from chitragupta.core.review import agenda, citation_coverage, claim_support
from chitragupta.core.review.verbatim_check._scan_cmd import INVOCATION as SCAN
from chitragupta.core.review import verbatim_cards  # noqa: F401

SLOW = {
    "corpus sync",
    "enrich",
    "review verbatim scan",
    "review verbatim-cards",
    "review agenda",
    "review support",
    "review reader",
    "draft render",
    "draft dossier declare-author",
    "draft dossier backups",
}


def test_exactly_the_ten_slow_verbs_are_marked_slow_on_their_invocation():
    ten = (
        *(sync.INVOCATION, enrich.INVOCATION, SCAN, results.INVOCATIONS["review verbatim-cards"]),
        results.INVOCATIONS["review reader"],
        *(agenda.INVOCATION, claim_support.INVOCATION, RENDER, DECLARE_AUTHOR, BACKUPS),
    )
    assert {invocation.verb for invocation in ten} == SLOW
    assert all(invocation.slow for invocation in ten)
    marked = {verb for verb, invocation in results.INVOCATIONS.items() if invocation.slow}
    assert marked == SLOW
    assert not Invocation("draft gate").slow
    assert Invocation("draft render", slow=True).slow


def test_an_invocation_keeps_its_arguments_in_declaration_order():
    scan = Invocation(
        "review verbatim scan",
        Positional("draft", kind="path"),
        Option("min_run", "--min-run", kind="int", config_default=lambda: 8),
        Option("gap", "--gap", kind="int", default=1),
        Flag("write", "--write"),
    )
    assert scan.verb == "review verbatim scan"
    assert [argument.name for argument in scan.arguments] == ["draft", "min_run", "gap", "write"]
    assert scan.arguments[1].config_default() == 8 and scan.arguments[2].config_default is None
    assert scan.arguments[2].default == 1


def test_an_argument_is_a_value():
    assert Option("k", "--k", kind="int", default=5) == Option("k", "--k", kind="int", default=5)
    assert Positional("draft").kind == "str"


DISCOVER = Invocation(
    "corpus discover",
    Positional("phrase"),
    Option("why", "--why", kind="words"),
    Flag("clusters", "--clusters"),
    Option("inflation", "--inflation", kind="float", default=2.0),
    Option("out", "--out", kind="path"),
    Option("k", "--k", kind="int", default=5),
)


def discover(**given):
    arguments = {"phrase": [], "why": None, "clusters": False, "inflation": 2.0}
    return DISCOVER.command({**arguments, "out": None, "k": 5, **given})


def test_the_command_is_the_layers_module_then_the_verb_then_json():
    assert discover() == "python -m chitragupta.corpus discover --json"


def test_a_positional_list_is_one_word_per_value_quoted_as_needed():
    assert discover(phrase=["digital twin", "x"]) == (
        "python -m chitragupta.corpus discover 'digital twin' x --json"
    )


def test_options_follow_the_declaration_not_the_order_given():
    command = discover(k=3, out="o.md", why=["a b", "c"], clusters=True)
    assert command == (
        "python -m chitragupta.corpus discover --why 'a b' c --clusters --out o.md --k 3 --json"
    )


def test_a_pairs_option_repeats_its_flag_for_every_two_values():
    points = Invocation("draft dossier points", Option("settle", "--settle", kind="pairs"))
    assert points.command({"settle": ["a", "same", "b", "cut"]}).endswith(
        " points --settle a same --settle b cut --json"
    )


def test_a_literal_default_is_left_out_and_any_other_value_written():
    assert discover(inflation=2.0, k=5) == discover()
    assert discover(inflation=2.5).endswith(" --inflation 2.5 --json")


def test_a_path_is_written_as_the_platform_spells_it():
    target = Path("out") / "o.md"
    assert discover(out=str(target)) == shlex.join(
        ["python", "-m", "chitragupta.corpus", "discover", "--out", str(target), "--json"]
    )


def test_an_append_option_repeats_its_flag_and_a_csv_joins_its_values():
    unit = Invocation(
        "draft unit contract",
        Positional("book", kind="path"),
        Option("sources", "--source", kind="append"),
        Option("formats", "--formats", kind="csv", default=("md", "tex", "pdf")),
    )
    arguments = {"book": "b", "sources": ["x_2024", "y_2023"], "formats": ("md",)}
    assert unit.command(arguments) == (
        "python -m chitragupta.draft unit contract b --source x_2024 --source y_2023 "
        "--formats md --json"
    )


def test_an_unset_positional_an_empty_list_and_false_are_left_out():
    status = Invocation(
        "draft dossier status",
        Positional("draft", kind="path"),
        Option("sources", "--source", kind="append"),
        Flag("all", "--all"),
    )
    assert status.command({"draft": None, "sources": [], "all": True}) == (
        "python -m chitragupta.draft dossier status --all --json"
    )


def test_an_append_option_given_one_value_as_text_is_written_once():
    style = Invocation("draft dossier style", Option("from_spec", "--from", kind="append"))
    assert style.command({"from_spec": "a_2020,b_2021"}) == (
        "python -m chitragupta.draft dossier style --from a_2020,b_2021 --json"
    )


def test_a_negated_flag_is_written_only_when_its_argument_is_false():
    commands = [
        RENDER.command({"input_path": "d.md", "collapse_citations": value})
        for value in (None, True, False)
    ]
    assert commands == [
        "python -m chitragupta.draft render d.md --json",
        "python -m chitragupta.draft render d.md --json",
        "python -m chitragupta.draft render d.md --no-collapse-citations --json",
    ]


def test_a_config_default_is_written_even_when_it_equals_the_declared_one():
    scan = Invocation(
        "review verbatim scan",
        Positional("draft", kind="path"),
        Option("min_run", "--min-run", kind="int", default=8, config_default=lambda: 8),
    )
    assert scan.command({"draft": "d.md", "min_run": 8}) == (
        "python -m chitragupta.review verbatim scan d.md --min-run 8 --json"
    )


def test_an_unset_config_default_is_written_as_the_value_a_run_resolves():
    resolved = []
    scan = Invocation(
        "review verbatim scan",
        Positional("draft", kind="path"),
        Option("min_run", "--min-run", kind="int", config_default=lambda: resolved[-1]),
    )
    resolved.append(6)
    assert scan.command({"draft": "d.md", "min_run": None}).endswith(" d.md --min-run 6 --json")
    resolved.append(9)
    assert scan.command({"draft": "d.md", "min_run": None}).endswith(" d.md --min-run 9 --json")


AGENDA = Invocation(
    "review agenda",
    Positional("draft", kind="path"),
    Option("formats", "--formats", kind="csv", default=("md", "tex", "pdf")),
    Option("accept", "--accept", kind="append", recorded=False),
    Option("baseline", "--baseline", kind="path"),
)


def test_an_unrecorded_option_is_left_out_whatever_its_value():
    arguments = {"draft": "d.md", "formats": ["md"], "accept": ["abc"], "baseline": None}
    assert AGENDA.command(arguments) == (
        "python -m chitragupta.review agenda d.md --formats md --json"
    )


def test_an_argument_the_builder_does_not_take_is_unset():
    assert AGENDA.command({"draft": "d.md"}) == "python -m chitragupta.review agenda d.md --json"


def test_a_csv_equal_to_its_default_is_left_out_as_a_list_or_a_tuple():
    for formats in (["md", "tex", "pdf"], ("md", "tex", "pdf")):
        assert AGENDA.command({"draft": "d.md", "formats": formats}).endswith(" d.md --json")
    assert AGENDA.command({"draft": "d.md", "formats": ["pdf", "md", "tex"]}).endswith(
        " d.md --formats pdf,md,tex --json"
    )


def test_an_option_path_is_written_as_the_platform_spells_it():
    baseline = Path("content") / "review" / "s.agenda.json"
    assert AGENDA.command({"draft": "d.md", "baseline": str(baseline)}) == shlex.join(
        [
            *("python", "-m", "chitragupta.review", "agenda", "d.md"),
            *("--baseline", str(baseline), "--json"),
        ]
    )


LEDGER = Invocation(
    "corpus ledger",
    Flag("list_all", "--list"),
    Option("status", "--status"),
    Option("citekey", "--citekey"),
    Option("collection", "--collection"),
    Flag("collections", "--collections"),
)
SEARCH = Invocation(
    "draft retrieve search",
    Positional("query"),
    Option("k", "--k", kind="int", default=5),
    Option("chars", "--chars", kind="int", default=500),
    Option("unit", "--unit", default="document"),
)
GATE = Invocation("draft gate", Positional("files", kind="path"))
PRUNE = Invocation(
    "draft dossier prune",
    Positional("draft", kind="path"),
    Option("citekeys", "--citekey", kind="append"),
    Flag("apply", "--apply"),
)


SURVEY = str(Path("content/drafts/dt/survey.md"))
SHORT = str(Path("content/drafts/s.md"))


def joined(*words):
    return shlex.join(["python", "-m", *words, "--json"])


class TestTheFiveShapesOfC2:
    def test_a_status_filter(self):
        assert LEDGER.command({"status": "parsed"}) == (
            "python -m chitragupta.corpus ledger --status parsed --json"
        )

    def test_a_quoted_query_with_options_in_parser_order_and_a_default_left_out(self):
        arguments = {"query": "digital twin", "unit": "passage", "k": 10, "chars": 500}
        assert SEARCH.command(arguments) == (
            "python -m chitragupta.draft retrieve search 'digital twin' "
            "--k 10 --unit passage --json"
        )

    def test_coverage_writes_each_query_then_write_and_leaves_the_default_k_out(self):
        arguments = {
            "draft": SURVEY,
            "queries": ["digital twin", "composability"],
            "k": 5,
            "write": True,
            "formats": ["md", "tex", "pdf"],
        }
        assert citation_coverage.INVOCATION.command(arguments) == joined(
            *("chitragupta.review", "coverage", SURVEY),
            *("--query", "digital twin", "--query", "composability", "--write"),
        )

    def test_a_scan_leaves_the_default_floor_and_the_default_gap_out(self):
        arguments = {"draft": SURVEY, "min_run": None, "gap": 1, "limit": None, "write": True}
        assert SCAN.command(arguments) == joined(
            "chitragupta.review", "verbatim", "scan", SURVEY, "--write"
        )
        assert SCAN.command({**arguments, "min_run": overlap.DEFAULT_N}) == (
            SCAN.command(arguments)
        )

    def test_a_positional_list(self):
        files = [str(Path("content/drafts/a.md")), str(Path("content/drafts/b.md"))]
        assert GATE.command({"files": files}) == joined("chitragupta.draft", "gate", *files)

    def test_an_append_option_keeps_the_order_given_before_a_later_flag(self):
        arguments = {"draft": SHORT, "apply": True, "citekeys": ["b_2024", "a_2023"]}
        assert PRUNE.command(arguments) == joined(
            *("chitragupta.draft", "dossier", "prune", SHORT),
            *("--citekey", "b_2024", "--citekey", "a_2023", "--apply"),
        )

    def test_a_flag_typed_first_lands_in_parser_order(self):
        arguments = {"input_path": SHORT, "fragment": True, "output_format": "tex"}
        assert RENDER.command({**arguments, "documentclass": "article"}) == joined(
            "chitragupta.draft", "render", SHORT, "--format", "tex", "--fragment"
        )
