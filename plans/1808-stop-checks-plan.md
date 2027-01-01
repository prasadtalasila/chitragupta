# Stop a check (#1808) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:executing-plans to implement this plan task-by-task.

**Goal:** A waiting or running check can be stopped, and changes nothing.

**Architecture:** The core files a report through a staging folder with a
commit gate. The webapp's queue can withdraw a call and the pool can close a
running worker's input. One route maps a draft and check to that call.

**Tech Stack:** Python, FastAPI, Vue, pytest, vitest.

**Spec:** [1808-stop-checks.md](1808-stop-checks.md)

## Global Constraints

- 100% line and branch coverage; at most 25 statements a function, 250 code
  lines a module. Tests carry no docstrings or full-line comments.
- `_queue.py` and `_runs.py` import nothing from FastAPI.
- `_spare_worker.py` imports nothing from `chitragupta.core` at module level.
- No citekey is generated, guessed or rewritten.
- One MINOR bump: 9.64.0.

## Review Focus

- A stop that arrives after the run finished: 200 with nothing stopped.
- A stop between the queue taking a call and its child starting: stopped.
- A render that fails: the run still files `.md` and `.json`.
- A second run of the same check right after a stop: accepted.
- A leftover staging folder: ignored by the report list, cleared later.

### Task 1: Staged filing

Files: `core/report_staging.py` (new), `core/review/__init__.py`,
`core/review/_run_record.py`, `core/review/agenda/`, each filing builder.

- `report_staging.filing(draft: Path)` context manager (nestable, each level
  commits its own); `staged(path: Path) -> Path` (the path itself outside a
  context); `digest_of(draft) -> str | None`; `close() -> bool` (False once
  the outermost commit has started).
- `files_a_report(build)` decorator under `@results.command`.
- `review.write`, `write_json`, `_run_record.write` write to `staged(path)`
  and return the final path. `write_json` adds `draft_digest`.
- Remove `_drop_earlier`, `_drop_renders`, `_restore`. `filed_formats` lists a
  render only when it is not older than the `.md`.
- [ ] Tests first: an exception or `KeyboardInterrupt` mid-run leaves the old
  files byte-identical; success moves all, `.run.json` last; closed gate
  discards. Then implement, run `tests/core tests/cli`, commit.

### Task 2: Staleness by digest

Files: `core/review/_filed_reports.py`, `_report_files.py`,
`agenda/_sources.py`, `core/draft/dossier/_steps_facts.py`.

- `older_than_draft(draft: Path, data: object, path: Path) -> bool`.
- [ ] Tests first: touched draft with the same bytes is current; edited draft
  with a restored mtime is stale; no digest falls back to mtime. Implement,
  run, commit.

### Task 3: Child programs

Files: `core/tex_engine.py` (`run` gains `input: str | None`),
`review/verbatim_check/_corpus.py`, `corpus/passages/__init__.py`,
`draft/render_output/_markdown_to_latex.py`, `tikz/_probe.py`.

- [ ] Tests first: each call goes through `tex_engine.run`; `input` reaches
  the program. Implement, run, commit.

### Task 4: Stop in the webapp, and the leftovers

Files: `webapp/_queue.py`, `_spare.py`, `_spare_worker.py`, `_runs.py`,
`_routes/_writes.py`, `_routes/review_writes.py`, `core/results.py`
(`RouteReason` gains `stopped`).

- `RunQueue.withdraw(future, error) -> bool`; `Spares.stop(future)`;
  `Stopped(Conflict)` with `REASON = "stopped"`; `InFlight.stoppable(key,
  stop)` and `InFlight.stop(draft, prefix) -> bool`.
- `POST /api/review/stop` `{draft, aid}` answers `{"stopped": bool}`.
- `_orphaned` calls `report_staging.close()` and does nothing when False.
- `_forget` drops only its own entry; a submit after close raises
  `Conflict(STOPPED)`; `FULL` says "queue of commands".
- [ ] Tests first for each line above and each Review Focus line. Implement,
  run `tests/webapp tests/feature-parity`, commit.

### Task 5: The page, documents and version

Files: `frontend/src/checks/`, `frontend/src/cards/{sources,verbatim}/`,
`frontend/src/api/`, `docs/`, `pyproject.toml`, `uv.lock`.

- [ ] Vitest first: Stop calls the route; `stopped` sets no problem; a single
  Run sends `formats: ["md"]`; Make the PDF sends none. Implement.
- [ ] Document Stop and the `md`-only Run on the pages that own them; bump to
  9.64.0; run `scripts/check_local.sh`, the full suite and the browser tests.
