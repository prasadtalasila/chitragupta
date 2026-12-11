"""Does the size of the retrieval window change the draft it feeds?

Each arm is the same checkout with only `draft retrieve`'s defaults
changed: the `search` snippet, the `evidence` window, or the unit. No
skill text changes, so a model that follows the skill sees the arm's
window. One survey task runs on the real corpus (not the five-paper
sample, where a 2,000-character window is most of a paper), in Claude
Code, and every finished draft is scored by the review layer.

    python bench/bench_snippet_length.py prepare --base SRC --deps SITE --out DIR
    DIR/venv-<arm>/bin/python bench/bench_snippet_length.py run-one --out DIR --arm s500 --run 1
    DIR/venv-s500/bin/python bench/bench_snippet_length.py score --out DIR
    python bench/bench_snippet_length.py report --out DIR

`prepare` copies SRC per arm, patches the defaults, and installs each
copy non-editable into a venv whose dependencies come from SITE through
a `.pth`. `run-one` refuses an interpreter whose installed defaults are
not its arm's. `score` runs every review with one interpreter, so only
the drafts differ between arms. The drafts quote real papers: keep DIR
out of this public repository.
"""

import argparse
import json
import os
import re
import shutil
import sqlite3
import statistics
import subprocess
import sys
from pathlib import Path

BENCH = Path(__file__).resolve().parent
sys.path.insert(0, str(BENCH))

from bench_skill_harnesses import (  # noqa: E402
    BINARIES,
    gate,
    harness_env,
    init_argv,
    run,
    without_terminal_policy,
)
from skill_bench_tasks import NON_INTERACTIVE, TO_THE_END  # noqa: E402

ARMS = {
    "s250": {"search": 250, "evidence": 300, "unit": "document"},
    "s500": {"search": 500, "evidence": 600, "unit": "document"},
    "s1000": {"search": 1000, "evidence": 1200, "unit": "document"},
    "s2000": {"search": 2000, "evidence": 2400, "unit": "document"},
    "passage": {"search": 500, "evidence": 600, "unit": "passage"},
}
CONTROL = "s500"
DRAFT = "content/drafts/dta/survey.md"
CORPUS_FILES = (
    "ledger.sqlite",
    "acronyms.toml",
    "retrieval_index.json",
    "retrieval_passage_index.json",
)
PROMPT = (
    "Use the survey-writer skill to draft a literature survey on digital twin "
    "architectures from this project's synced corpus. " + NON_INTERACTIVE + "My answers: "
    "the slug is dta/survey, so the draft is content/drafts/dta/survey.md; the reader is "
    "a PhD committee reading the background chapter of a thesis on engineering digital "
    "twins; it covers reference architectures and standards for digital twins (ISO 23247 "
    "among them), how architectures separate the physical, data, model and service "
    "layers, how a twin is kept synchronised with its asset, and the reported gaps "
    "between reference architectures and concrete implementations; it does not cover "
    "machine-learning methods except where a source ties them to the architecture; "
    "there is no collection, so use the whole corpus and omit --collection; dialect "
    "en-GB; about 1,500-2,000 words; no outline, choose the sub-themes yourself; no "
    "figure. Where the sources disagree, say so in the text. Mark any point only one "
    "source supports." + TO_THE_END
)


def _swap(text: str, old: str, new: str, path: Path) -> str:
    if text.count(old) != 1:
        raise SystemExit(f"{path}: expected one {old!r}, found {text.count(old)}")
    return text.replace(old, new)


def patch(tree: Path, arm: dict) -> None:
    core = tree / "chitragupta/core/draft/retrieve.py"
    text = core.read_text(encoding="utf-8")
    text = _swap(text, "EVIDENCE_CHARS = 600", f"EVIDENCE_CHARS = {arm['evidence']}", core)
    text = _swap(
        text,
        'Option("chars", "--chars", kind="int", default=500)',
        f'Option("chars", "--chars", kind="int", default={arm["search"]})',
        core,
    )
    text = _swap(text, "chars: int = 500,", f"chars: int = {arm['search']},", core)
    if arm["unit"] == "passage":
        text = _swap(
            text,
            'Option("unit", "--unit", default=DOCUMENT)',
            'Option("unit", "--unit", default=PASSAGE)',
            core,
        )
    core.write_text(text, encoding="utf-8")
    cli = tree / "chitragupta/cli/draft/retrieve.py"
    text = cli.read_text(encoding="utf-8")
    text = _swap(
        text,
        'default=500, help="Snippet size (default 500)"',
        f'default={arm["search"]}, help="Snippet size (default {arm["search"]})"',
        cli,
    )
    text = _swap(
        text,
        'choices=("document", "passage"),\n        default="document",',
        f'choices=("document", "passage"),\n        default="{arm["unit"]}",',
        cli,
    )
    cli.write_text(text, encoding="utf-8")


DEFAULTS_PROBE = """
import json
from chitragupta.cli.draft import retrieve as cli
from chitragupta.core.draft import retrieve
parser = cli.build_parser()
search = parser.parse_args(["search", "q"])
evidence = parser.parse_args(["evidence", "q", "--citekey", "k"])
print(json.dumps({"search": search.chars, "evidence": evidence.chars, "unit": search.unit,
                  "file": retrieve.__file__}))
"""


def installed_defaults(python: str, config: Path) -> dict:
    done = subprocess.run(
        [python, "-I", "-c", DEFAULTS_PROBE],
        env={**harness_env(), "CONFIG_PATH": str(config)},
        cwd=config.parent,
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(done.stdout)


def prepare(args) -> None:
    args.out.mkdir(parents=True, exist_ok=True)
    for name, arm in ARMS.items():
        tree = args.out / f"src-{name}"
        if tree.exists():
            shutil.rmtree(tree)
        shutil.copytree(args.base, tree, symlinks=True)
        patch(tree, arm)
        venv = args.out / f"venv-{name}"
        if venv.exists():
            shutil.rmtree(venv)
        subprocess.run([sys.executable, "-m", "venv", str(venv)], check=True)
        site = next((venv / "lib").glob("python*/site-packages"))
        (site / "deps.pth").write_text(f"{args.deps}\n", encoding="utf-8")
        subprocess.run(
            [
                "uv",
                "pip",
                "install",
                "-q",
                "--no-deps",
                "--python",
                str(venv / "bin/python"),
                str(tree),
            ],
            check=True,
        )
        print(name, installed_defaults(str(venv / "bin/python"), args.corpus / "config.toml"))


def project_for(out: Path, arm: str, k: int) -> Path:
    return out / "runs" / arm / f"run-{k}" / "project"


def build_project(args, project: Path) -> None:
    if project.exists():
        shutil.rmtree(project)
    project.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        init_argv("claude", project, args.base),
        cwd=args.base,
        check=True,
        stdout=subprocess.DEVNULL,
    )
    without_terminal_policy(project, args.base)
    shutil.copy(args.corpus / "config.toml", project / "config.toml")
    content = project / "content"
    content.mkdir(exist_ok=True)
    for name in CORPUS_FILES:
        shutil.copy2(args.corpus / "content" / name, content / name)
    shutil.copytree(
        args.corpus / "content" / "parsed", content / "parsed", copy_function=shutil.copy2
    )


USER_CONFIG = Path(os.environ.get("CLAUDE_CONFIG_DIR", Path.home() / ".claude"))


# A run under the operator's own config loads their hooks, plugins, skills and
# CLAUDE.md, which then shape the prose being measured (every run of the first
# record carried a SessionStart hook's style rules). Only the login is shared.
def clean_config(folder: Path) -> Path:
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True)
    (folder / ".credentials.json").symlink_to(USER_CONFIG / ".credentials.json")
    return folder


def user_setup_loaded(log: Path) -> list:
    for line in log.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event.get("subtype") == "init":
            return [p.get("name") for p in event.get("plugins", []) if p.get("path") != "builtin"]
    return ["no init event"]


def run_one(args) -> None:
    want = ARMS[args.arm]
    have = installed_defaults(sys.executable, args.corpus / "config.toml")
    if any(have[key] != want[key] for key in want):
        raise SystemExit(f"interpreter is not arm {args.arm}: {have}")
    BINARIES["claude"] = shutil.which("claude")
    project = project_for(args.out, args.arm, args.run)
    build_project(args, project)
    os.environ["CLAUDE_CONFIG_DIR"] = str(clean_config(project.parent / "claude-config"))
    log = project.parent / "transcript.jsonl"
    outcome = run("claude", project, PROMPT, log, args.timeout)
    outcome.update(
        arm=args.arm,
        run=args.run,
        gate=gate(project, DRAFT),
        defaults=have,
        user_setup=user_setup_loaded(log),
    )
    (project.parent / "outcome.json").write_text(json.dumps(outcome, indent=2), encoding="utf-8")
    print(json.dumps(outcome), flush=True)


RETRIEVE = re.compile(r"chitragupta\.draft\s+retrieve\s+(search|evidence)\b")
TRUNCATING_PIPE = re.compile(r"\|\s*(cut|head|tail|sed|grep|awk)\b")
FLAG_VALUE = re.compile(r"--(chars|windows|unit|k)[ =]([\w]+)")
PARSED_TEXT = re.compile(r"content/parsed/[\w.-]+\.txt")


def _tool_events(log: Path):
    for line in log.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        content = (event.get("message") or {}).get("content")
        if isinstance(content, list):
            yield from (c for c in content if isinstance(c, dict))


def _result_text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(c.get("text", "") for c in content if isinstance(c, dict))
    return ""


def transcript_audit(log: Path) -> dict:
    commands: dict = {}
    seen = {"search": 0, "evidence": 0}
    audit = {
        "retrieve_calls": {"search": 0, "evidence": 0},
        "truncated_calls": 0,
        "flags": {},
        "parsed_text_reads": 0,
    }
    for item in _tool_events(log):
        if item.get("type") == "tool_use":
            text = json.dumps(item.get("input", {}))
            audit["parsed_text_reads"] += len(PARSED_TEXT.findall(text))
            modes = RETRIEVE.findall(text)
            if not modes:
                continue
            commands[item["id"]] = modes
            for mode in modes:
                audit["retrieve_calls"][mode] += 1
            audit["truncated_calls"] += bool(TRUNCATING_PIPE.search(text))
            for flag, value in FLAG_VALUE.findall(text):
                if not value.startswith("$"):
                    audit["flags"].setdefault(flag, []).append(value)
        elif item.get("type") == "tool_result" and item.get("tool_use_id") in commands:
            modes = commands[item["tool_use_id"]]
            mode = "evidence" if "evidence" in modes else "search"
            seen[mode] += len(_result_text(item.get("content")))
    audit["seen_chars"] = seen
    return audit


def review(project: Path, *argv: str) -> dict | list | None:
    done = subprocess.run(
        [sys.executable, "-m", "chitragupta.review", *argv],
        cwd=project,
        env=harness_env(),
        capture_output=True,
        text=True,
        check=False,
    )
    try:
        return json.loads(done.stdout)
    except json.JSONDecodeError:
        return {"error": (done.stderr or done.stdout)[-2000:], "exit": done.returncode}


CITE = re.compile(r"@([\w:.\-]+)")


def draft_shape(project: Path, draft: str) -> dict:
    text = (project / draft).read_text(encoding="utf-8")
    body = re.sub(r"^---\n.*?\n---\n", "", text, flags=re.S)
    groups = re.findall(r"\[(@[^\]]+)\]", body)
    keys = [k for g in groups for k in CITE.findall(g)]
    return {
        "words": len(re.findall(r"\b\w+\b", body)),
        "citation_groups": len(groups),
        "citations": len(keys),
        "distinct_citekeys": len(set(keys)),
    }


def _ledger_keys(project: Path) -> set:
    with sqlite3.connect(project / "content" / "ledger.sqlite") as con:
        return {row[0] for row in con.execute("SELECT citekey FROM items")}


def dossier_shape(project: Path) -> dict:
    found = list((project / "content/dossiers").rglob("evidence.md"))
    if not found:
        return {}
    folder = found[0].parent
    evidence = folder.joinpath("evidence.md").read_text(encoding="utf-8")
    rejected = folder / "rejected.md"
    rows = [
        line.split("|")
        for line in folder.joinpath("retrieval.md").read_text(encoding="utf-8").splitlines()
        if line.startswith("| 20")
    ]
    by_mode: dict = {}
    for cells in rows:
        mode, chars = cells[2].strip(), cells[6].strip()
        entry = by_mode.setdefault(mode, {"calls": 0, "chars": 0})
        entry["calls"] += 1
        entry["chars"] += int(chars or 0)
    return {
        "kept": len(re.findall(r"^## `", evidence, flags=re.M)),
        "quotes": len(re.findall(r"^-?\s*quote:", evidence, flags=re.M)),
        "rejected": len(
            _ledger_keys(project)
            & set(re.findall(r"[\w:.\-]+", rejected.read_text(encoding="utf-8")))
        )
        if rejected.exists()
        else 0,
        "retrieval": by_mode,
    }


AIDS = {
    "support": ("support",),
    "quotation": ("quotation",),
    "uncited": ("uncited",),
    "synthesis": ("synthesis",),
    "provenance": ("provenance",),
    "verbatim": ("verbatim", "scan"),
}
WRITTEN = ("--json", "--formats", "md")


def score_project(project: Path, draft: str = DRAFT) -> dict:
    scores: dict = {"shape": draft_shape(project, draft), "dossier": dossier_shape(project)}
    for name, verb in AIDS.items():
        write = () if name == "provenance" else ("--write",)
        scores[name] = review(project, *verb, draft, *WRITTEN, *write)
    scores["agenda"] = review(project, "agenda", draft, *WRITTEN)
    return scores


def score(args) -> None:
    for outcome_file in sorted(args.out.glob("runs/*/run-*/outcome.json")):
        folder = outcome_file.parent
        target = folder / "scores.json"
        if target.exists() and not args.again:
            continue
        project = folder / "project"
        result = {"outcome": json.loads(outcome_file.read_text(encoding="utf-8"))}
        result["audit"] = transcript_audit(folder / "transcript.jsonl")
        result["cost"] = transcript_cost(folder / "transcript.jsonl")
        if (project / DRAFT).exists():
            chroma = project / "content" / "chroma"
            if args.chroma:
                shutil.copytree(args.chroma, chroma)
            try:
                result.update(score_project(project))
            finally:
                if args.chroma:
                    shutil.rmtree(chroma, ignore_errors=True)
        target.write_text(json.dumps(result, indent=2), encoding="utf-8")
        print(folder, flush=True)


def transcript_cost(log: Path) -> dict:
    for line in reversed(log.read_text(encoding="utf-8", errors="replace").splitlines()):
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event.get("type") == "result":
            return {
                "turns": event.get("num_turns"),
                "usd": event.get("total_cost_usd"),
                "is_error": event.get("is_error"),
            }
    return {}


def _count(items, key) -> dict:
    counts: dict = {}
    for item in items or []:
        counts[str(item.get(key))] = counts.get(str(item.get(key)), 0) + 1
    return counts


def _pick(payload, *keys) -> dict:
    if not isinstance(payload, dict) or "error" in payload:
        return {key: None for key in keys}
    return {key: payload.get(key) for key in keys}


def summarise(scores: dict) -> dict:
    row = {
        "gate": scores["outcome"].get("gate"),
        "minutes": round(scores["outcome"].get("seconds", 0) / 60, 1),
        "usd": scores.get("cost", {}).get("usd"),
        "turns": scores.get("cost", {}).get("turns"),
    }
    audit = scores["audit"]
    row.update(
        search_calls=audit["retrieve_calls"]["search"],
        evidence_calls=audit["retrieve_calls"]["evidence"],
        truncated_calls=audit["truncated_calls"],
        chars_flags=",".join(audit["flags"].get("chars", [])),
        windows_flags=",".join(audit["flags"].get("windows", [])),
        unit_flags=",".join(audit["flags"].get("unit", [])),
        seen_search_chars=audit["seen_chars"]["search"],
        seen_evidence_chars=audit["seen_chars"]["evidence"],
        parsed_text_reads=audit["parsed_text_reads"],
    )
    if "shape" not in scores:
        return row
    row.update(scores["shape"])
    dossier = scores.get("dossier") or {}
    retrieval = dossier.get("retrieval", {})
    row.update(
        kept=dossier.get("kept"),
        rejected=dossier.get("rejected"),
        quotes_recorded=dossier.get("quotes"),
        logged_search_chars=retrieval.get("search", {}).get("chars", 0),
        logged_evidence_chars=retrieval.get("evidence", {}).get("chars", 0),
    )
    support = scores.get("support") or {}
    values = [f["score"] for f in support.get("findings", []) if f.get("score") is not None]
    row.update(
        support_scored=len(values),
        support_mean=round(statistics.mean(values), 3) if values else None,
        support_median=round(statistics.median(values), 3) if values else None,
        support_below_half=round(sum(v < 0.5 for v in values) / len(values), 3) if values else None,
    )
    provenance = scores.get("provenance") or {}
    bands = _count(provenance.get("findings"), "band")
    row.update(provenance_findings=sum(bands.values()), provenance_bands=bands)
    row.update(
        {
            f"quotation_{k}": v
            for k, v in _pick(
                scores.get("quotation"), "quotes_total", "found", "absent", "unverifiable"
            ).items()
        }
    )
    row.update(
        {
            f"uncited_{k}": v
            for k, v in _pick(scores.get("uncited"), "sentences_total", "uncited", "bare").items()
        }
    )
    row.update(
        {
            f"synthesis_{k}": v
            for k, v in _pick(
                scores.get("synthesis"),
                "units_total",
                "uncited",
                "single_source",
                "multi_source",
                "single_source_pct",
            ).items()
        }
    )
    verbatim = scores.get("verbatim") or {}
    findings = verbatim.get("findings") or []
    row.update(
        verbatim_findings=_count(findings, "severity"),
        verbatim_unquoted_words=sum(
            f.get("matched_words") or 0 for f in findings if not f.get("quoted")
        ),
        verbatim_tiers_not_run=[t.get("tier") for t in verbatim.get("tiers_not_run") or []],
    )
    agenda = scores.get("agenda") or {}
    items = agenda.get("items") or []
    row.update(
        agenda_objective=agenda.get("objective_class_count"),
        agenda_items=len(items),
        agenda_unattended=sum(bool(i.get("unattended")) for i in items),
        agenda_classes=_count(items, "class"),
    )
    return row


NUMERIC = (
    "gate",
    "minutes",
    "usd",
    "search_calls",
    "evidence_calls",
    "truncated_calls",
    "seen_search_chars",
    "seen_evidence_chars",
    "logged_search_chars",
    "logged_evidence_chars",
    "words",
    "citations",
    "distinct_citekeys",
    "kept",
    "rejected",
    "quotes_recorded",
    "support_scored",
    "support_mean",
    "support_median",
    "support_below_half",
    "provenance_findings",
    "quotation_quotes_total",
    "quotation_found",
    "quotation_absent",
    "uncited_sentences_total",
    "uncited_uncited",
    "synthesis_units_total",
    "synthesis_single_source",
    "synthesis_multi_source",
    "synthesis_single_source_pct",
    "verbatim_unquoted_words",
    "agenda_objective",
    "agenda_items",
    "agenda_unattended",
)


def _num(value: float) -> str:
    if abs(value) >= 100:
        return f"{value:,.0f}"
    return f"{value:.3g}" if isinstance(value, float) else str(value)


def report(args) -> None:
    rows = []
    for path in sorted(args.out.glob("runs/*/run-*/scores.json")):
        scores = json.loads(path.read_text(encoding="utf-8"))
        rows.append(
            {"arm": scores["outcome"]["arm"], "run": scores["outcome"]["run"], **summarise(scores)}
        )
    (args.out / "summary.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    arms = [arm for arm in ARMS if any(r["arm"] == arm for r in rows)]
    lines = ["| metric | " + " | ".join(arms) + " |", "|---|" + "---:|" * len(arms)]
    for key in NUMERIC:
        cells = []
        for arm in arms:
            values = [r.get(key) for r in rows if r["arm"] == arm and r.get(key) is not None]
            if not values:
                cells.append("--")
                continue
            spread = f" ({_num(min(values))}-{_num(max(values))})" if len(values) > 1 else ""
            cells.append(f"{_num(statistics.mean(values))}{spread}")
        lines.append(f"| {key} | " + " | ".join(cells) + " |")
    table = "\n".join(lines) + "\n"
    (args.out / "summary.md").write_text(table, encoding="utf-8")
    print(table)


def self_check() -> None:
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        core = root / "chitragupta/core/draft/retrieve.py"
        cli = root / "chitragupta/cli/draft/retrieve.py"
        core.parent.mkdir(parents=True)
        cli.parent.mkdir(parents=True)
        core.write_text(
            'EVIDENCE_CHARS = 600\nOption("chars", "--chars", kind="int", default=500)\n'
            'Option("unit", "--unit", default=DOCUMENT)\n    chars: int = 500,\n'
        )
        cli.write_text(
            'default=500, help="Snippet size (default 500)"\n'
            'choices=("document", "passage"),\n        default="document",\n'
        )
        patch(root, {"search": 2000, "evidence": 2400, "unit": "passage"})
        text = core.read_text() + cli.read_text()
        assert "EVIDENCE_CHARS = 2400" in text and "default=PASSAGE" in text, text
        assert "chars: int = 2000" in text and 'default="passage"' in text, text
        assert "500" not in text and "600" not in text, text

        log = root / "t.jsonl"
        use = {
            "type": "tool_use",
            "id": "a",
            "input": {
                "command": "python -m chitragupta.draft retrieve evidence q --citekey k "
                "--chars 900 --windows 1 | cut -c1-700; cat content/parsed/k.txt"
            },
        }
        result = {"type": "tool_result", "tool_use_id": "a", "content": "x" * 42}
        other = {"type": "tool_result", "tool_use_id": "b", "content": "y" * 99}
        log.write_text(
            "\n".join(json.dumps({"message": {"content": [c]}}) for c in (use, result, other))
            + "\nnot json\n"
        )
        audit = transcript_audit(log)
        assert audit["retrieve_calls"] == {"search": 0, "evidence": 1}, audit
        assert audit["truncated_calls"] == 1 and audit["parsed_text_reads"] == 1, audit
        assert audit["flags"] == {"chars": ["900"], "windows": ["1"]}, audit
        assert audit["seen_chars"] == {"search": 0, "evidence": 42}, audit

    row = summarise(
        {
            "outcome": {"gate": 0, "seconds": 120},
            "audit": audit,
            "support": {"findings": [{"score": 0.2}, {"score": 0.8}, {"score": 0.4}]},
        }
    )
    assert row["minutes"] == 2.0 and "support_mean" not in row, row
    assert _num(1234.4) == "1,234" and _num(0.4567) == "0.457" and _num(3) == "3"
    assert _count([{"k": "a"}, {"k": "a"}, {"k": None}], "k") == {"a": 2, "None": 1}


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--base", type=Path, required=True)
    p.add_argument("--deps", type=Path, required=True)
    p.add_argument("--corpus", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.set_defaults(func=prepare)
    p = sub.add_parser("run-one")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--base", type=Path, required=True)
    p.add_argument("--corpus", type=Path, required=True)
    p.add_argument("--arm", choices=ARMS, required=True)
    p.add_argument("--run", type=int, required=True)
    p.add_argument("--timeout", type=int, default=5400)
    p.set_defaults(func=run_one)
    p = sub.add_parser("score")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--again", action="store_true")
    p.add_argument("--chroma", type=Path)
    p.set_defaults(func=score)
    p = sub.add_parser("report")
    p.add_argument("--out", type=Path, required=True)
    p.set_defaults(func=report)
    args = parser.parse_args(argv)
    self_check()
    args.func(args)


if __name__ == "__main__":
    main()
