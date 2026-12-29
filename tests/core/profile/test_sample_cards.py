import re
from pathlib import Path

import pytest

from chitragupta.core.profile import parse, term_key

CARDS = Path(__file__).resolve().parents[3] / "assets" / "profiles" / "readers" / "cards"
NAMES = ("ece", "me", "cs", "ece-me", "ece-cs", "ece-me-cs")

OLD_TERMS = {
    "ece": (
        (
            "calculus | matrices | eigenvalues | ordinary differential equations | Euler and "
            "Runge-Kutta steps | probability | Bayes' theorem | Gaussian | random processes | "
            "noise | Fourier and Laplace transforms | circuits | RC time constants | resonance | "
            "transfer functions | PID | Bode plots | stability | state-space models | finite "
            "state machines | Python functions, lists and dictionaries | timers | interrupts | "
            "serial ports | sensor interfacing | Raspberry Pi | TCP and UDP"
        ),
        (
            "sampling theorem | quantisation noise | central limit theorem | partial differential "
            "equations | I2C | the OSI layers | the web | cloud storage | the internet of things "
            "| NumPy arrays | queues ordered by priority"
        ),
        (
            "fatigue | stress | stiffness | bearing wear | gearbox | pump curve | heat transfer | "
            "finite elements | computational fluid dynamics | REST API | JSON | database | schema "
            "| publish/subscribe | container | version control | DevOps | transaction | Python "
            "classes | stiff equations | Markov chain | Petri net | surrogate model | confidence "
            "interval | state estimation | real-time factor"
        ),
    ),
    "me": (
        (
            "calculus | differential equations | matrices | eigenvalues | probability | "
            "regression | Newton's laws | vibration of a mass and spring | fatigue | heat "
            "transfer | pipe flow | pump performance | sensors | actuators | feedback | PID | "
            "transfer functions | basic PLC programs"
        ),
        (
            "how finite elements and CFD work | vibration modes | verification and validation | "
            "accuracy against resolution | data acquisition | design of experiments | "
            "microcontrollers | digital twin"
        ),
        (
            "API | HTTP | JSON | database | schema | network protocol | container | version "
            "control | DevOps | Python syntax | step-by-step solvers | stiff equations | "
            "state-space form | state estimation | Markov chain | surrogate model | real-time "
            "factor"
        ),
    ),
    "cs": (
        (
            "programs with functions, loops, recursion, lists and dictionaries | exceptions | "
            "files | calling a web API to fetch data | unit tests | code review | version control "
            "in a small team | user stories and quality attributes | coupling | cohesion | "
            "separation of concerns | information hiding | layered, client-server, event-driven "
            "and microservice styles | REST as a style | API design | contracts (preconditions, "
            "postconditions, invariants) | refactoring | semantic versioning"
        ),
        (
            "continuous integration | build and dependency tools | logging | mocking | technical "
            "debt | risk | fault and failure | UML | trees and graphs | sorting | the cost of an "
            "algorithm"
        ),
        (
            "HTTP methods and status codes | JSON | database | SQL | index | transaction | schema "
            "| publish/subscribe | broker | container | process | thread | data race | "
            "idempotency | DevOps | edge and cloud | authentication | rate of change | "
            "differential equation | matrix | eigenvalue | probability distribution | standard "
            "deviation | confidence interval | Bayes' rule | Markov chain | sensor | actuator | "
            "bus | register | sampling | aliasing | quantisation | calibration | torque | inertia "
            "| fatigue | stress | bearing | stiffness | heat flow | feedback | gain | setpoint | "
            "stability | solver | step size | stiff equations | state-space form | finite "
            "elements | surrogate model | state estimation | real-time factor"
        ),
    ),
    "ece-me": (
        (
            "calculus | ordinary differential equations | matrices | eigenvalues | probability | "
            "Bayes' theorem | the normal distribution | free-body diagrams | moment of inertia | "
            "feedback | PID | transfer functions | Bode plots | sensors and actuators | reading "
            "an engineering drawing | small programs with loops, functions and arrays"
        ),
        (
            "resonance and damping | time constant | voltage, current and resistance | partial "
            "differential equations | analogue-to-digital conversion | resolution against "
            "accuracy | microcontroller | computer networks in outline"
        ),
        (
            "API | REST | HTTP | JSON | database | schema | index | broker | publish/subscribe | "
            "container | version control | DevOps | what a listing in Python or YAML does | "
            "fatigue | stress | stiffness | bearing | gearbox | pump curve | heat transfer | "
            "finite elements | computational fluid dynamics | sampling theorem | aliasing | "
            "quantisation | bus | register | stiff equations | Euler's step | state-space form | "
            "state machine | random process | Markov chain | Petri net | surrogate model | "
            "confidence interval | state estimation | real-time factor | digital twin"
        ),
    ),
    "ece-cs": (
        (
            "programs with functions, loops, recursion, lists and dictionaries | reading and "
            "writing files | Boolean logic | school algebra"
        ),
        (
            "layers that hide the one below | fetching data from the web | sorting and searching "
            "| trees and graphs | the cost of an algorithm"
        ),
        (
            "API | REST | HTTP methods and status codes | JSON | database | schema | index | "
            "transaction | broker | publish/subscribe | container | process | thread | data race "
            "| idempotency | unit test | version control | coupling | contract | DevOps | sensor "
            "| actuator | bus | register | sampling | aliasing | quantisation | resolution "
            "against accuracy | calibration | feedback | gain | setpoint | stability | PID | "
            "transfer function | torque | inertia | fatigue | stress | stiffness | bearing | "
            "gearbox | pump curve | heat flow | finite elements | computational fluid dynamics | "
            "rate of change | differential equation | matrix | eigenvalue | probability "
            "distribution | standard deviation | confidence interval | Bayes' rule | Markov chain "
            "| solver | step size | stiff equations | state-space form | state machine | Petri "
            "net | surrogate model | state estimation | real-time factor | digital twin"
        ),
    ),
    "ece-me-cs": (
        (
            "programs with functions, loops, recursion, lists or arrays, and text | school "
            "algebra | the idea of a function of a variable"
        ),
        ("sorting and searching | the cost of an algorithm"),
        (
            "API | REST | HTTP | JSON | database | schema | index | transaction | broker | "
            "publish/subscribe | container | process | thread | data race | idempotency | unit "
            "test | version control | coupling | contract | DevOps | what a listing in Python or "
            "YAML does | sensor | actuator | bus | register | network protocol | sampling | "
            "aliasing | quantisation | resolution against accuracy | calibration | feedback | "
            "gain | setpoint | stability | PID | transfer function | torque | inertia | vibration "
            "| fatigue | stress | stiffness | bearing | gearbox | pump curve | heat flow | finite "
            "elements | computational fluid dynamics | rate of change | differential equation | "
            "matrix | eigenvalue | probability distribution | standard deviation | confidence "
            "interval | Bayes' rule | random process | Markov chain | solver | step size | stiff "
            "equations | state-space form | state machine | Petri net | surrogate model | state "
            "estimation | real-time factor | digital twin"
        ),
    ),
}
SHAPE = {
    "ece": (12, 6, True),
    "me": (11, 6, True),
    "cs": (11, 7, True),
    "ece-me": (14, 6, False),
    "ece-cs": (15, 6, False),
    "ece-me-cs": (18, 6, False),
}
STARTS = {"ece-me": 7, "ece-cs": 7, "ece-me-cs": 7}


def _read(name):
    return parse((CARDS / f"{name}.md").read_text(encoding="utf-8"))


def test_the_six_samples_are_the_only_files():
    assert sorted(p.stem for p in CARDS.glob("*")) == sorted(NAMES)
    assert all(re.fullmatch(r"[a-z0-9-]{1,40}", name) for name in NAMES)


@pytest.mark.parametrize("name", NAMES)
def test_a_sample_reads_without_a_problem(name):
    card, problems = _read(name)
    assert problems == [] and card.title == name.upper().replace("-", " + ")
    assert card.reader.startswith(("An ", "A "))


@pytest.mark.parametrize("name", NAMES)
def test_every_old_term_is_in_exactly_one_list(name):
    card, _ = _read(name)
    lists = (card.free, card.remind, card.explain)
    for old, now in zip(OLD_TERMS[name], lists, strict=True):
        assert [t.term for t in now] == old.split(" | ")
    keys = [term_key(t.term) for found in lists for t in found]
    assert len(keys) == len(set(keys))


@pytest.mark.parametrize("name", NAMES)
def test_nothing_else_of_a_sample_is_lost(name):
    card, _ = _read(name)
    meanings, beliefs, by_chapter = SHAPE[name]
    assert (len(card.meanings), len(card.beliefs)) == (meanings, beliefs)
    assert bool(card.chapters) is by_chapter
    assert len(card.start) == STARTS.get(name, 0)


def test_the_chapter_notes_stay_with_their_chapters():
    ece, me, cs = (_read(name)[0].chapters for name in ("ece", "me", "cs"))
    assert [line for line in ece.splitlines() if line.startswith("### ")][-1] == "### 7 Simulators"
    assert "Schmitt trigger for chattering and hysteresis" in ece
    assert "repeatability of a rig" in me and "tests it can pass" in cs
    assert ece.count("### ") == me.count("### ") == cs.count("### ") == 7
