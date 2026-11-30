from chitragupta.core.invocation import Flag, Invocation, Option, Positional


def test_an_invocation_keeps_its_arguments_in_declaration_order():
    scan = Invocation(
        "review verbatim scan",
        Positional("draft", kind="path"),
        Option("min_run", "--min-run", kind="int", config_default=True),
        Option("gap", "--gap", kind="int", default=1),
        Flag("write", "--write"),
    )
    assert scan.verb == "review verbatim scan"
    assert [argument.name for argument in scan.arguments] == ["draft", "min_run", "gap", "write"]
    assert scan.arguments[1].config_default and not scan.arguments[2].config_default
    assert scan.arguments[2].default == 1


def test_an_argument_is_a_value():
    assert Option("k", "--k", kind="int", default=5) == Option("k", "--k", kind="int", default=5)
    assert Positional("draft").kind == "str"
