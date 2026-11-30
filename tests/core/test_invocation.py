import shlex
from pathlib import Path

from chitragupta.core.invocation import Flag, Invocation, Option, Positional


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

