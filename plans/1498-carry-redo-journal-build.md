<!-- markdownlint-disable MD013 -->

# Carry redo journal: implementation plan

Status: built, 2026-12-16

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make `draft carry --apply` and the webapp's Undo all-or-nothing, including across a crash, by routing every write through a redo journal whose commit point is one rename.

**Architecture:** A new standard-library module `core/_journal.py` stages every new file as a hidden temp beside its destination, records the intent in `content/.journal/<id>.pending.json`, commits by renaming it to `<id>.committed.json`, then places each temp with `os.replace`. Recovery rolls committed journals forward and pending ones back. Carry's `apply.py` and `undo.py` build one transaction each; `put_back.py` is deleted.

**Tech Stack:** Python 3.11+ standard library (`os`, `fcntl` / `msvcrt`, `hashlib`, `json`), pytest, FastAPI (webapp), Vue 3 + vitest (banner).

**Spec:** [plans/1498-carry-redo-journal.md](1498-carry-redo-journal.md). Read it first; this plan argues from it.

## Global Constraints

- Branch `1498-carry-journal`, one PR for #1498. Every commit before the last is a PATCH bump; the last task makes the issue's single MINOR bump, `9.22.4` → `9.23.0` (or the next MINOR above whatever `main` holds when it merges). No release without the owner's say-so.
- No AI co-author trailers in commits ([no-ai-coauthors]). Commit subjects follow `plans/827-commit-message-format.md`.
- Line **and** branch coverage stays at 100%. The only platform pragma is `# pragma: no cover-windows` (`coveragerc-windows.toml`), for symlink-only and POSIX-only branches. There is no POSIX-side pragma: cover the `msvcrt` branch on Linux with a fake `msvcrt` module and a patched `sys.platform`, as `tests/` does for `core/tokens/_log.py`.
- Comments and docstrings only for critical constraints; none in tests (house style).
- No citekey is generated, guessed or rewritten in any test fixture; reuse the carry fixtures in `tests/core/draft/carry/conftest.py`.
- `core/_journal.py` imports nothing from `chitragupta.core.draft`.
- Temp name: `.<name>.<id>.jtmp`, beside the destination. Journal folder: `config.CONTENT_DIR / ".journal"`.
- After the commit the carry wins: a temp present is always placed, even over a destination edited since (owner, 2026-12-16).
- Recovery writes only at webapp start-up and inside `carry --apply` / Undo; every read path only reports (owner, 2026-12-16).
- Test env in this worktree: `cp config.toml.example config.toml` once; run Python tests as `/workspace/.venv-full/bin/python -m pytest …` from the worktree root, never after activating that venv.

## Review Focus

1. **A carry interrupted by Ctrl-C during staging** — expected: nothing live changed, no temp or journal left, the refusal says nothing was written. Test in Task 4.
2. **Two carries into the same target at once (CLI and webapp)** — expected: the second is refused with 409 before staging, never interleaved. Test in Task 2.
3. **Backups, `export` and snapshots meeting `content/.journal/` or a stray `.jtmp`** — expected: neither is bundled, listed as a draft or figure, or snapshotted. Test in Task 7.
4. **A disk that fills while staging the last of several temps** — expected: earlier temps deleted, live files byte-identical, message names the cause. Test in Task 4.
5. **Recovery meeting a journal it cannot parse (truncated by a crash mid-intent)** — expected: a pending one is removed with its `.jtmp` files found by the id in their names; a committed one is never truncated (it was fsynced before the rename) and, if unreadable, is reported, not deleted. Test in Task 3.

---

### Task 1: An OS file lock

**Files:**

- Create: `chitragupta/core/_file_lock.py`
- Test: `tests/core/test_file_lock.py`

**Interfaces:**

- Produces: `class Busy(Exception)`; `held(path: Path) -> ContextManager[None]` takes an exclusive non-blocking lock on `path` (created if absent), raising `Busy` if another process holds it; `is_held(path: Path) -> bool` (True when the lock cannot be taken right now; False also for a missing file).

- [ ] **Step 1: Write the failing tests**

```python
def test_a_second_holder_is_told_busy(tmp_path):
    lock = tmp_path / "x.lock"
    with held(lock):
        assert is_held_elsewhere_in_child(lock)  # spawn a subprocess that calls is_held(lock)
    assert not is_held(lock)

def test_a_dead_holders_lock_is_free(tmp_path):
    lock = tmp_path / "x.lock"
    run_child_that_takes_lock_and_exits_without_release(lock)
    with held(lock):
        pass
```

Use `subprocess.run([sys.executable, "-c", …])` for the second process; `flock` locks are per open file description, so an in-process second `open` must also report busy — add `test_a_second_open_in_this_process_is_busy`.

- [ ] **Step 2: Run** `/workspace/.venv-full/bin/python -m pytest tests/core/test_file_lock.py -q` — expected FAIL (module missing).
- [ ] **Step 3: Implement.** POSIX: `fcntl.flock(fd, LOCK_EX | LOCK_NB)`; Windows: `msvcrt.locking(fd, LK_NBLCK, 1)` at offset 0. Map `BlockingIOError` / `OSError(EACCES)` to `Busy`. Release and close in `finally`; do not delete the file in `held`.
- [ ] **Step 4: Run** the same command — expected PASS; then `--cov=chitragupta.core._file_lock --cov-branch` shows 100%.
- [ ] **Step 5: Commit** `Add an OS file lock for multi-file writers (#1498)`.

### Task 2: The journal transaction

**Files:**

- Create: `chitragupta/core/_journal.py`
- Test: `tests/core/test_journal.py`

**Interfaces:**

- Consumes: Task 1's `held`, `is_held`, `Busy`; `core._atomic_write.write_atomically` is **not** used (temps are written directly).
- Produces:
  - `@dataclass(frozen=True) class Write: path: Path; data: bytes`
  - `@dataclass(frozen=True) class Delete: path: Path`
  - `Step = Write | Delete`
  - `class Unplaced(TypedDict): path: str; reason: str` (path relative to `config.PROJECT_ROOT`, POSIX)
  - `@dataclass class Outcome: overwritten: list[str]; unplaced: list[Unplaced]`
  - `class NotWritten(Refusal)`: `REASON = "not_written"`, `http_status = 500`, exit code 1. Raised for an `OSError` before the commit; message `f"{what} failed before anything was written: {error}. Nothing was changed."`
  - `run(txid: str, what: str, steps: list[Step], *, guard: Callable[[Path], None], before_commit: Callable[[], None]) -> Outcome`
  - `journal_dir() -> Path` returning `config.CONTENT_DIR / ".journal"`
  - `paths_in_flight(paths: Iterable[Path]) -> list[str]`: ids of journals (live or abandoned) naming any of `paths`; read-only.

- [ ] **Step 1: Write the failing tests** (each uses a `tmp` content dir via the existing `project` fixture):
  - `test_a_transaction_places_every_write_and_delete_in_order` — after `run`, files hold the new bytes, deleted ones are gone, `journal_dir()` holds no `*.json`, no `*.jtmp` exists anywhere under `CONTENT_DIR`; `Outcome(overwritten=[], unplaced=[])`.
  - `test_an_oserror_while_staging_deletes_temps_and_raises_not_written` — monkeypatch the temp writer to raise `OSError("disk full")` on the 3rd step; assert `NotWritten` matching `"disk full"`, live bytes unchanged, no `*.jtmp`, no journal file, folders it made removed.
  - `test_a_refusal_from_before_commit_leaves_nothing` — `before_commit` raises `Conflict`; same assertions, and the `Conflict` propagates unchanged.
  - `test_a_guard_refusal_at_intent_writes_nothing`.
  - `test_a_failure_after_commit_retries_once_then_reports_unplaced` — `os.replace` fails twice for one path; `Outcome.unplaced == [{"path": …, "reason": …}]`; the committed journal stays; other paths are placed.
  - `test_a_live_transaction_on_the_same_path_is_refused_409` — hold `<other>.lock` and write `<other>.committed.json` naming the path; `run` raises `Conflict`.
  - `test_keyboard_interrupt_while_placing_is_deferred_until_placed`.
  - `test_paths_in_flight_names_the_journal_holding_a_path`.
- [ ] **Step 2: Run** `/workspace/.venv-full/bin/python -m pytest tests/core/test_journal.py -q` — expected FAIL.
- [ ] **Step 3: Implement `run`** in the spec's order: take `journal_dir()/".lock"` → take `<txid>.lock` → finish abandoned journals naming these paths (Task 3's `recover(only=paths)`; stub it to a no-op in this task and wire it in Task 3) → refuse on a live one → `guard` each path → write `<txid>.pending.json` (`{"id", "what", "steps": [{"op": "write"|"delete", "path", "temp", "sha256", "replaces"}], "made": [...]}`, paths relative to `PROJECT_ROOT`), fsync file and folder (skip folder fsync on Windows) → release `.lock` → stage temps (mkdir parents, recording each folder made in `made` and rewriting the pending journal before the first temp under it), fsync each → `before_commit()` → re-hash every destination against `replaces` and raise `Conflict` on a mismatch → `os.replace(pending, committed)` + folder fsync → place (shared function with Task 3, deferring SIGINT the way `cli/_run.py`'s `_break_interrupts` does) → delete journal and `<txid>.lock`. Any exception before the commit: delete temps, made folders (if empty), pending journal; wrap `OSError` as `NotWritten`, re-raise anything else.
- [ ] **Step 4: Run** — expected PASS, 100% line/branch for `_journal.py`.
- [ ] **Step 5: Commit** `Add a redo journal for multi-file writes (#1498)`.

### Task 3: Recovery

**Files:**

- Modify: `chitragupta/core/_journal.py`
- Test: `tests/core/test_journal_recovery.py`

**Interfaces:**

- Produces: `recover(only: Iterable[Path] | None = None) -> list[tuple[str, Outcome]]` — for every journal whose `<id>.lock` is not held (and, if `only` is given, which names one of those paths): committed → place (idempotent table in the spec) and delete; pending → delete its `.jtmp` temps (found from the journal, or by `*.{id}.jtmp` under `CONTENT_DIR` if the journal is unreadable), remove its made folders if empty, delete it; a lone lock → delete. An unreadable committed journal is kept and reported as `Unplaced(path=<journal>, reason="unreadable")`.

- [ ] **Step 1: Write the failing tests**, each abandoning a transaction at one boundary by monkeypatching to raise `SystemExit` and then releasing its locks:
  - `test_crash_after_each_step_recovers_to_all_or_nothing` — parametrise over boundaries `["intent", "stage-1", "stage-all", "commit", "place-1", "place-all"]`; before `commit` assert live bytes equal the originals; from `commit` on assert they equal the target bytes.
  - `test_recovery_twice_is_a_no_op`.
  - `test_a_destination_edited_before_its_temp_is_placed_is_overwritten_and_named` — `Outcome.overwritten == [path]` (owner's 1B).
  - `test_a_destination_edited_after_it_was_placed_is_left_alone`.
  - `test_a_live_journal_is_not_touched` (its lock held).
  - `test_an_unreadable_pending_journal_is_cleaned_by_temp_names` and `test_an_unreadable_committed_journal_is_kept_and_reported`.
  - `test_recover_only_touches_journals_naming_those_paths`.
- [ ] **Step 2: Run** `/workspace/.venv-full/bin/python -m pytest tests/core/test_journal_recovery.py -q` — FAIL.
- [ ] **Step 3: Implement `recover`** and wire it into `run`'s step 1 as `recover(only=step paths)`.
- [ ] **Step 4: Run** both journal test files — PASS, 100% coverage.
- [ ] **Step 5: Commit** `Recover an abandoned journal on the next carry (#1498)`.

### Task 4: Carry writes through the journal; symlinked roots refused

**Files:**

- Modify: `chitragupta/core/draft/carry/apply.py`, `chitragupta/core/draft/carry/assets.py`, `chitragupta/core/draft/carry/command.py`, `chitragupta/core/verdicts.py`, `chitragupta/cli/draft/carry.py`
- Delete: `chitragupta/core/draft/carry/put_back.py`
- Test: `tests/core/draft/carry/test_carry_apply.py`, `tests/cli/test_run.py`, `tests/cli/draft/test_carry_cli.py` (or wherever the carry CLI tests live)

**Interfaces:**

- Consumes: Task 2's `run`, `Write`, `Outcome`, `NotWritten`.
- Produces:
  - `assets.inside(path: Path, roots: list[Path]) -> Path` (moved from `put_back.py`, same behaviour) and `assets.confined` refusing a symlink in **every** folder from below `config.DRAFTS_DIR` / `config.DOSSIERS_DIR` down to `path` (`content/drafts/a/b/x.md` checks `a`, `a/b`; never the two content folders themselves).
  - `Applied` gains `overwritten: list[str]` and `unplaced: list[Unplaced]`.
  - `CarryPayload` gains `unplaced: list[Unplaced]` and `overwritten: list[str]` (both `[]` on a dry run).
  - `VERDICTS["draft carry"] = "chitragupta.core.draft.carry.command:carry_verdict"`; `carry_verdict(payload) -> int` returns 3 when `payload["unplaced"]`, else 0.
- [ ] **Step 1: Replace the five put-back tests** in `test_carry_apply.py` (lines 142–330, named `…puts_back…`, `…failing_put_back…`, `…interrupt_after_a_write…`, `…folder_turned_symlink_before_the_put_back…`) with:
  - `test_a_write_failing_mid_move_writes_nothing_and_leaves_no_record` — failure injected in the journal's temp writer at the evidence path; `NotWritten`; `_content() == before`; no `carries/`.
  - `test_an_interrupt_while_staging_writes_nothing`.
  - `test_a_placement_failing_twice_still_carries_and_names_the_unplaced_file` — `Applied["unplaced"]` names it; the record exists.
  - `test_a_symlinked_topic_folder_is_refused_before_any_write` (`# pragma`-free test, skipped on Windows as the existing symlink tests are) and `test_a_symlinked_nested_topic_folder_is_refused`.
  - `test_a_symlinked_content_drafts_folder_is_allowed`.
  - In the CLI tests: `test_carry_exits_3_and_warns_when_a_file_is_unplaced` — stderr has one `[warning]` line naming the file; `--json` result carries `unplaced`.
- [ ] **Step 2: Run** `/workspace/.venv-full/bin/python -m pytest tests/core/draft/carry tests/cli -q -k carry` — FAIL.
- [ ] **Step 3: Implement.** `apply_carry` keeps `_stale`, the `inside` loop and the snapshots, then calls `run(carry, "The carry", steps, guard=lambda p: inside(p, roots), before_commit=lambda: _absent_all(plan.created) or _refuse_stale(plan))` with `steps = [Write(p, b) for p, b in plan.writes.items()] + [Write(record, body)] + [Write(p, (read(p) + appended…).encode()) for each append]` — the appends become whole-file writes built with `dossier_edits.appended(dossier_edits.read(p), text)`. `append()` stays only if Undo still needs it after Task 5; otherwise delete it. Update the module docstring (no `put_back`). CLI: print `[warning] Carried, but … still to be placed: <files>. The next carry or Undo on these drafts, or the next webapp start, places them.` on stderr when `unplaced`, and `main`'s docstring mentions exit 3.
- [ ] **Step 4: Run** the Step 2 command and `tests/core/test_write_census.py` — PASS (census fixed in Task 6 if it fails here only on `put_back` keys: remove those keys now).
- [ ] **Step 5: Commit** `Carry through the redo journal and refuse a symlinked topic folder (#1498)`.

### Task 5: Undo through the journal

**Files:**

- Modify: `chitragupta/core/draft/carry/undo.py`
- Test: `tests/core/draft/carry/test_carry_undo.py`

**Interfaces:**

- Consumes: Task 2's `run`, Task 4's `assets.inside`.
- Produces: `Undone` gains `unplaced: list[Unplaced]` and `overwritten: list[str]`.
- [ ] **Step 1: Replace** `test_a_failing_delete_puts_back…`, `test_a_failing_undo_log_puts_back…`, `test_a_failing_undo_put_back_names…` (lines 365–430) with `test_a_failing_delete_before_commit_undoes_nothing_and_the_carry_stays_undoable`, `test_a_failing_log_write_undoes_nothing`, `test_an_undo_placement_failing_twice_names_the_unplaced_file`, and `test_a_crash_mid_undo_is_finished_by_the_next_undo_or_carry_on_those_drafts`.
- [ ] **Step 2: Run** `/workspace/.venv-full/bin/python -m pytest tests/core/draft/carry/test_carry_undo.py -q` — FAIL.
- [ ] **Step 3: Implement.** One `run(new_id, "The Undo", steps, guard=…, before_commit=lambda: _refuse_if_changed(record))` with steps in today's order: `Write` each restore (bytes read from the snapshot copy), `Delete` each created file then the record, then `Write` each `revisions.md` whole-file with its entry (`dossier_edits.logged` + `appended`). `new_id` follows the carry-id pattern `%Y%m%d-%H%M%S-<hex4>`. Delete `_undone`/`_logged`'s `Held` use; update the module docstring.
- [ ] **Step 4: Run** all of `tests/core/draft/carry` — PASS.
- [ ] **Step 5: Commit** `Undo a carry through the redo journal (#1498)`.

### Task 6: Webapp start-up recovery, reporting, census

**Files:**

- Modify: `chitragupta/webapp/_executor.py` (`lifespan`), `chitragupta/core/draft/carry/undo.py` (`carry_records`), `chitragupta/webapp/_routes/carry.py` (`CarryList`), `chitragupta/core/draft/dossier/_status.py`, `tests/core/test_write_census.py`, `frontend/src/carry/CarryBanner.vue`, `frontend/src/carry/CarriesPanel.vue`; regenerate schemas with `/workspace/.venv-full/bin/python -m scripts.gen_schemas`.
- Test: `tests/webapp/test_carry_routes.py` (or the existing carry route test file), `tests/core/draft/dossier/test_status*.py`, `frontend/src/carry/*.test.ts`

**Interfaces:**

- Consumes: Task 3's `recover`, Task 2's `paths_in_flight`.
- Produces: `CarryList` gains `unfinished: list[str]` (journal ids naming the draft or its dossier, via `paths_in_flight`); the dossier status entry gains `unfinished_carries: list[str]`, printed as one text line `Unfinished carry <id>: the next carry or Undo on this draft, or the next webapp start, finishes it.`; `CATEGORIES` gains `"journal"` and every `_journal.py` / `_file_lock.py` writer is registered under it (the start-up call is reached from no policy row).
- [ ] **Step 1: Write the failing tests:** `test_webapp_start_finishes_an_abandoned_committed_journal`; `test_the_carry_list_reports_an_unfinished_journal_and_writes_nothing`; `test_dossier_status_reports_an_unfinished_carry_and_writes_nothing`; `test_a_dry_run_reports_and_does_not_recover`; vitest: the banner shows the `unplaced` warning, the Carries panel shows the unfinished line.
- [ ] **Step 2: Run** `/workspace/.venv-full/bin/python -m pytest tests/webapp tests/core/draft/dossier tests/core/test_write_census.py -q -k "carry or status or census"` and `cd frontend && npx vitest run src/carry` — FAIL.
- [ ] **Step 3: Implement**; `lifespan` calls `recover()` before `yield` and logs each outcome through the existing event/notice path. Keep the initial-JS budget test green (it had about 30 B spare): if the banner change costs bytes, move the new text into an already lazy-loaded chunk.
- [ ] **Step 4: Run** the Step 2 commands plus `tests/test_schemas_current.py` — PASS.
- [ ] **Step 5: Commit** `Finish an abandoned carry at webapp start and report it everywhere else (#1498)`.

### Task 7: Keep the journal out of backups; docs; MINOR bump

**Files:**

- Modify: the export / backup / snapshot walkers if they would pick up `content/.journal/` or `*.jtmp` (find them with `grep -rn "gate-seen" chitragupta/core` — they already skip that sibling); `docs/CARRY-TEXT.md` (the failure paragraph at lines ~211–224 and Undo's ~254), `docs/CLI.md` (carry exit table: add `3`, "Carried, but files still to be placed; the next carry or Undo on these drafts, or the next webapp start, places them"), `docs/ARCHITECTURE.md` (row for `core/_journal.py` and `core/_file_lock.py`; `put_back` gone), `docs/SECURITY.md` (symlinked topic folder rule), `pyproject.toml` version, the spec's `Status:` line.
- Test: `tests/core/draft/dossier/test_archive*.py` / export tests; the docs tests (`tests/test_features_doc.py` and friends).
- [ ] **Step 1: Write** `test_export_and_snapshots_skip_the_journal_folder_and_temps`.
- [ ] **Step 2: Run** it — FAIL if any walker includes them (if it passes on first run, keep it as a pin and note that no walker needed changing).
- [ ] **Step 3: Implement** the skip; edit the docs; bump to the next MINOR; set the spec's status to "built" with the PR number once known.
- [ ] **Step 4: Run** the full suite: `/workspace/.venv-full/bin/python -m pytest -q --cov --cov-branch` (100% line and branch), `cd frontend && npx vitest run && npm run build`, `markdownlint-cli2 "plans/**/*.md" "docs/**/*.md"`, and `scripts/check_local.sh` with `.venv-full` activated for pylint/ruff.
- [ ] **Step 5: Commit** `Document the carry journal and bump the minor version (#1498)`.
