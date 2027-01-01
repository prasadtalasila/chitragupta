import pytest

from chitragupta.core import config
from chitragupta.core.profile import catalogue

WORDS = 'does = "d"\ncheck = "c"\ntier = "sensor"\nreader = "any"\nneeds = "nothing"\n'
ARCS = f"""
[CA1]
name = "Open on a scene"
{WORDS}because = "open in four moves"
fit = {{ survey = "must not" }}

[CA2]
name = "Raise the need"
{WORDS}
[SA3]
name = "A case first"
alias = "EG1"
"""
EXAMPLES = f'[EG1]\nname = "A case before the rule"\n{WORDS}'
SHAPES = """
[CS1]
name = "The frame"
says = "Open. Then teach."
steps = ["CA1", "SS1"]
when = "w"
costs = "c"

[SS1]
name = "The lesson"
says = "Teach."
steps = ["CA2", "SA3"]
when = "w"
costs = "c"
unsuited = { survey = "it holds the claim back", digest = "it teaches" }
"""
MISTAKES = """
[PF20]
name = "No limit"
compared = "c"
unmet = "u"
tier = "sensor"
today = "Nothing"
"""
RULES = '"§4.8" = "A case first"\n'
FILES = {
    "arcs": ARCS,
    "examples": EXAMPLES,
    "shapes": SHAPES,
    "mistakes": MISTAKES,
    "rules": RULES,
}
OWN = '[X-riddle]\nname = "Open on a riddle"\ndoes = "d"\ncheck = "c"\n'


def write(folder, **changed):
    folder.mkdir(exist_ok=True)
    for stem, text in (FILES | changed).items():
        (folder / f"{stem}.toml").write_text(text, encoding="utf-8")
    return folder


@pytest.fixture
def small(tmp_path):
    return catalogue.load(write(tmp_path / "catalogue"))


@pytest.fixture
def own(tmp_path, monkeypatch):
    content = tmp_path / "content"
    path = content / "profiles" / "writing" / "techniques.toml"
    path.parent.mkdir(parents=True)
    monkeypatch.setattr(config, "CONTENT_DIR", content)
    monkeypatch.setattr(config, "OWN_TECHNIQUES_PATH", path)
    return path


def only_fault(small):
    found, faults = catalogue.with_own(small)
    assert found == small
    (only,) = faults
    assert only.id == ""
    assert "techniques.toml" in only.text
    return only.text


def test_load_sorts_every_entry_into_its_kind(small):
    assert list(small.techniques) == ["CA1", "CA2", "EG1"]
    assert list(small.aliases) == ["SA3"]
    assert list(small.shapes) == ["CS1", "SS1"]
    assert list(small.mistakes) == ["PF20"]
    assert small.rules == {"§4.8": "A case first"}
    assert small.pages == {"arcs": ("CA1", "CA2", "SA3"), "examples": ("EG1",)}


@pytest.mark.parametrize(
    ("changed", "named"),
    [
        ({"arcs": ARCS + "[CA9]\n"}, ("arcs.toml", "CA9")),
        ({"shapes": SHAPES + "[CS9]\n"}, ("shapes.toml", "CS9")),
        ({"mistakes": "[PF9]\n"}, ("mistakes.toml", "PF9")),
        ({"mistakes": MISTAKES.replace("PF20", "EG1")}, ("mistakes.toml", "EG1")),
        ({"rhythm": EXAMPLES}, ("rhythm.toml", "EG1")),
        ({"arcs": ARCS.replace('"EG1"', '"EG7"')}, ("SA3", "EG7")),
        ({"arcs": ARCS.replace('"EG1"', '"SA3"')}, ("SA3",)),
        ({"shapes": SHAPES.replace('"CA2"', '"PF20"')}, ("SS1", "PF20")),
        ({"shapes": SHAPES.replace('"CA2"', '"CS1"')}, ("CS1", "itself")),
        ({"arcs": "[CA1"}, ("arcs.toml",)),
        ({"rules": '"§4.8" = 3'}, ("rules.toml", "§4.8")),
        ({"rules": '"4.8" = "x"'}, ("rules.toml", "4.8")),
    ],
)
def test_load_refuses_a_broken_catalogue(tmp_path, changed, named):
    with pytest.raises(catalogue.CatalogueError) as raised:
        catalogue.load(write(tmp_path / "catalogue", **changed))
    assert all(each in str(raised.value) for each in named)


def test_two_files_with_one_mistake_id_as_a_technique_are_refused(tmp_path):
    pf20 = EXAMPLES.replace("EG1", "PF20") + EXAMPLES
    with pytest.raises(catalogue.CatalogueError, match="PF20"):
        catalogue.load(write(tmp_path / "catalogue", examples=pf20))


def test_technique_follows_an_alias(small):
    assert catalogue.technique(small, "CA1").id == "CA1"
    assert catalogue.technique(small, "SA3").id == "EG1"


@pytest.mark.parametrize("id", ["PF20", "CS1", "ZZ9"])
def test_technique_is_none_for_what_cannot_be_chosen(small, id):
    assert catalogue.technique(small, id) is None


def test_steps_open_an_inner_shape_in_place(small):
    assert [each.id for each in catalogue.steps(small, "CS1")] == ["CA1", "CA2", "EG1"]


@pytest.mark.parametrize(
    ("shape", "genre", "said"),
    [
        ("CS1", "tutorial", ()),
        ("CS1", "digest", ("SS1 The lesson: it teaches",)),
        ("SS1", "survey", ("SS1 The lesson: it holds the claim back",)),
        (
            "CS1",
            "survey",
            (
                "CA1 Open on a scene: open in four moves",
                "SS1 The lesson: it holds the claim back",
            ),
        ),
    ],
)
def test_unsuited_gives_every_reason(small, shape, genre, said):
    assert catalogue.unsuited(small, shape, genre) == said


def test_with_no_file_of_ones_own_nothing_changes(small, own):
    assert catalogue.with_own(small) == (small, [])


def test_an_authors_technique_joins_and_leaves_the_shipped_ones_alone(small, own):
    own.write_text(OWN, encoding="utf-8")
    found, faults = catalogue.with_own(small)
    assert faults == []
    assert catalogue.technique(found, "X-riddle").name == "Open on a riddle"
    assert "X-riddle" not in small.techniques


def test_one_bad_entry_of_the_authors_does_not_stop_the_other(small, own):
    own.write_text(OWN + "[CA1]\n", encoding="utf-8")
    found, faults = catalogue.with_own(small)
    assert "X-riddle" in found.techniques
    assert found.techniques["CA1"] == small.techniques["CA1"]
    assert [each.id for each in faults] == ["CA1"]


def test_a_byte_order_mark_and_windows_line_ends_are_read(small, own):
    own.write_bytes(b"\xef\xbb\xbf" + OWN.replace("\n", "\r\n").encode())
    found, faults = catalogue.with_own(small)
    assert faults == []
    assert "X-riddle" in found.techniques


def test_a_file_that_is_not_toml_is_one_fault_with_its_line(small, own):
    own.write_text(OWN + "name = \n", encoding="utf-8")
    assert "line 5" in only_fault(small)


def test_a_file_that_is_not_utf8_is_one_fault(small, own):
    own.write_bytes(b'[X-a]\nname = "caf\xe9"\n')
    assert "UTF-8" in only_fault(small)


@pytest.mark.parametrize("value", ["9" * 5000, "[" * 20000])
def test_a_file_that_the_reader_gives_up_on_is_one_fault(small, own, value):
    own.write_text(f"[X-a]\nname = {value}\n", encoding="utf-8")
    only_fault(small)


def test_a_folder_in_its_place_is_one_fault(small, own):
    own.mkdir()
    only_fault(small)


def test_a_symlink_is_one_fault_and_is_not_followed(small, own, tmp_path):
    (tmp_path / "elsewhere.toml").write_text(OWN, encoding="utf-8")
    own.symlink_to(tmp_path / "elsewhere.toml")
    assert "symlink" in only_fault(small)


def test_a_folder_that_leads_outside_content_is_one_fault(small, own, tmp_path):
    outside = tmp_path / "outside"
    own.parent.rename(outside)
    (outside / "techniques.toml").write_text(OWN, encoding="utf-8")
    own.parent.symlink_to(outside, target_is_directory=True)
    assert "outside" in only_fault(small)
