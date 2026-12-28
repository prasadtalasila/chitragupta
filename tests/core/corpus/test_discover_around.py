import pytest

from chitragupta.cli.corpus import discover
from chitragupta.core.corpus.discover import build_discover
from chitragupta.core.refusals import UsageRefused
from tests.core.corpus.test_discover import write_artefacts
from tests.core.corpus.test_discover_graph import write_phrase_files

SIZES = {"alpha": 4, "beta": 3, "delta": 1, "far": 2, "gamma": 2, "island": 5, "zeta": 2}
OVERLAP = {
    ("alpha", "beta"): 2,
    ("alpha", "gamma"): 1,
    ("delta", "alpha"): 1,
    ("zeta", "beta"): 1,
    ("gamma", "far"): 1,
}
SEMANTIC = [("alpha", "zeta"), ("alpha", "beta")]


@pytest.fixture
def topics(isolated_config):
    papers = [f"p{n}" for n in range(1, 6)]
    nodes = [
        {"label": label, "provenance": "emergent" if label == "beta" else "seed", "size": size}
        for label, size in SIZES.items()
    ]
    overlap = [
        {"a": a, "b": b, "jaccard": 0.1, "overlap_coeff": 0.1, "p_value": 0.1, "shared": papers[:n]}
        for (a, b), n in OVERLAP.items()
    ]
    semantic = [{"a": a, "b": b, "similarity": 0.6, "bridge": papers[:2]} for a, b in SEMANTIC]
    graph = {
        "n_docs": 5,
        "topics": nodes,
        "edges_overlap": overlap,
        "edges_semantic": semantic,
        "hierarchy": [],
    }
    held = [
        {
            "label": node["label"],
            "provenance": node["provenance"],
            "members": [{"citekey": each, "score": 0.5} for each in papers[: node["size"]]],
        }
        for node in nodes
    ]
    write_artefacts(isolated_config, graph=graph, topic_set={"topics": held, "uncovered": []})
    write_phrase_files()


def found(*names, **options):
    return build_discover(around=list(names), **options)


def steps(payload):
    return [(topic["label"], topic["step"], topic["shared"]) for topic in payload["topics"]]


def labels(payload):
    return [topic["label"] for topic in payload["topics"]]


def test_the_nearest_come_first_then_those_sharing_most(topics):
    payload = found("alpha")
    assert steps(payload) == [
        ("alpha", 0, 0),
        ("beta", 1, 2),
        ("delta", 1, 1),
        ("gamma", 1, 1),
        ("zeta", 1, 0),
    ]
    assert payload["view"] == "around"
    assert payload["steps"] == 1
    assert payload["families"] == ["overlap", "semantic"]
    assert (payload["total"], payload["corpus"]) == (5, 7)


def test_a_topic_two_choices_share_comes_once_with_both_added_up(topics):
    payload = found("zeta", "alpha")
    assert payload["chosen"] == ["zeta", "alpha"]
    assert steps(payload)[:3] == [("zeta", 0, 0), ("alpha", 0, 0), ("beta", 1, 3)]
    assert labels(payload).count("beta") == 1


def test_two_steps_reach_no_third(topics):
    assert labels(found("beta", steps="2")) == ["beta", "alpha", "zeta", "delta", "gamma"]
    assert labels(found("beta", steps="all"))[-1] == "far"
    assert found("beta", steps="all")["steps"] == "all"
    assert "island" not in labels(found("beta", steps="all"))


def test_a_family_walks_only_its_own_links(topics):
    assert "zeta" not in labels(found("alpha", family="overlap"))
    assert labels(found("alpha", family="semantic")) == ["alpha", "beta", "zeta"]
    assert found("alpha", family="semantic")["families"] == ["semantic"]


def test_the_limit_counts_the_chosen_and_never_drops_one(topics):
    payload = found("alpha", limit=2)
    assert labels(payload) == ["alpha", "beta"]
    assert payload["total"] == 5
    assert labels(found("alpha", "far", limit=1)) == ["alpha", "far"]


def test_labels_match_whole_and_ignoring_case_only(topics):
    payload = found("ALPHA", "alph", "alpha")
    assert payload["chosen"] == ["alpha"]
    assert payload["missing"] == ["alph"]


def test_nothing_known_is_an_empty_answer(topics):
    payload = found("nothing")
    assert (payload["topics"], payload["total"], payload["corpus"]) == ([], 0, 7)


def test_a_chosen_topic_stays_through_the_filters_and_is_counted(topics):
    payload = found("delta", min_papers=2)
    assert labels(payload) == ["delta", "alpha"]
    assert payload["corpus"] == 7
    assert found("alpha", min_papers=2)["corpus"] == 6
    only = found("alpha", origins="emergent")
    assert labels(only) == ["alpha", "beta"]
    assert only["corpus"] == 2


@pytest.mark.parametrize(
    "options, said",
    [
        ({"around": ["alpha"], "steps": "0"}, "--steps takes a positive number, or 'all'."),
        ({"around": ["alpha"], "steps": "some"}, "--steps takes a positive number, or 'all'."),
        ({"around": ["alpha"], "steps": "²"}, "--steps takes a positive number, or 'all'."),
        ({"around": ["alpha"], "limit": 0}, "--limit must be 1 or more."),
        ({"steps": "2"}, "--steps and --limit need --around."),
        ({"limit": 4}, "--steps and --limit need --around."),
        ({"around": ["alpha"], "groups": 2}, "--groups is its own view: "),
        ({"around": ["alpha"], "paper": "p1"}, "--around is its own view: give it topics"),
    ],
)
def test_it_refuses(topics, options, said):
    with pytest.raises(UsageRefused) as refusal:
        build_discover(**options)
    assert str(refusal.value).startswith(said)


def test_the_text_lists_each_topic_and_ends_with_how_many(topics, capsys):
    assert discover.main(["--around", "alpha", "nothing", "--limit", "3"]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "0  alpha",
        "1  beta   2 shared",
        "1  delta  1 shared",
        "",
        "3 of 5 topics around alpha; 7 in the corpus.",
        "Not in the graph: nothing.",
    ]


def test_the_text_of_nothing_known(topics, capsys):
    assert discover.main(["--around", "nothing"]) == 0
    assert capsys.readouterr().out == "Not in the graph: nothing.\n"
