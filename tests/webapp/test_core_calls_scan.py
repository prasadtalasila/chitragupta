import ast
import importlib
import inspect

import pytest

from tests.conftest import REPO_ROOT

WEBAPP = REPO_ROOT / "chitragupta" / "webapp"
CORE = "chitragupta.core"
WORKING_DIRECTORY = frozenset(
    {"os.chdir", "os.fchdir", "os.getcwd", "os.getcwdb", "pathlib.Path.cwd"}
)

PURE = "pure: works on its arguments alone and reads no project file"
POLICY = "the approval policy: judges a tool call from its words and the layout, reads no corpus"
HOOK = "runs in OpenCode's hook process, which the server does not host"
STARTUP = "runs at the server's start or in an agent's setup, before any core call of a route"
RUNTIME = "the webapp's runtime folder or scope file, outside the project's corpus and drafts"
SIGN_OFF = "reads one spec or unit file for a sign-off card's digest, never the ledger"
WATCHED = "inside draft_watch.gate, which DraftBinding runs through Sessions.run on the executor"
NAMED = "names one archive, only in a server run outside the root: lists drafts, reads manifests"
CONTAINMENT = "resolves one path's links to confine it before the core runs, reads no file"
CHOICES = "reads the shipped layout names once, at import, as a route's choices"
CONFINED = "confined() states a path from where the core resolves it, and moves nothing"
AUTHORED = "inside confirming or perform, run only on the executor or, if slow, in a spare child"
PICKS = "inside _targets or _pick, which the pick routes run only on the executor"
SAVED = "inside _read or _save, which the draft text routes run only on the executor"
KEPT = "inside _keep, which the skeleton route runs only on the executor"
CARRIED = "inside _carry, _undone or _list, which the carry routes run only on the executor"
FEEDBACK = "inside _place or rechecked, which the route and the relay run only on the executor"
QUERIES = "inside _save, _copy or _send, which the query routes run only on the executor"
SUMMARY = "pure: words, checks or names a summary from its arguments, and reads no project file"
REWRITE = "inside _new, prepared or checked_reply, run only on the executor"
CARDS = "inside _problems or _saved, which the card routes run only on the executor"
STARTED = "at start-up, before the server takes a request, so nothing else is running"
DOSSIER_SAVED = (
    "inside _list, _read or _save, which the dossier-file routes run only on the executor"
)
REVIEW_FILES = "inside _files or _index, which the review-file routes run only on the executor"
RENDER_FILES = "inside _files or _markdown, which the rendered routes run only on the executor"
TOKEN_OFFSET = "one stat of the token log's size, taken before the turn so its marks follow it"
REFILED = "reads the filed uncited report's genre and renders in the refile's own arguments"
VERBS = "reads what a builder is registered under or hides, in memory, and no project file"
ABSENT = "one look for the file a form names, so its field can say that it is not there"

SETUP = "the setup server has no core executor and loads no configuration; saves hold a lock"
STARTS = "before the setup server listens, or as it stops"

REGISTER = {
    ("setup/app.py", "chitragupta.core.settings.doctor_report.run"): SETUP,
    ("setup/app.py", "chitragupta.core.settings.checks.review"): SETUP,
    ("setup/app.py", "chitragupta.core.settings.commands.change_rows"): SETUP,
    ("setup/app.py", "chitragupta.core.settings.commands.row"): SETUP,
    ("setup/app.py", "chitragupta.core.settings.file.read"): SETUP,
    ("setup/app.py", "chitragupta.core.settings.save.save"): SETUP,
    ("setup/serve.py", "chitragupta.core.policy.guard.refuse_always"): STARTS,
    ("setup/serve.py", "chitragupta.core.project_root.discover_setup_root"): STARTS,
    ("setup/serve.py", "chitragupta.core.settings.file.read"): STARTS,
    ("setup/serve.py", "chitragupta.core.webapp_build.missing_build_message"): STARTS,
    ("setup/serve.py", "chitragupta.core.webapp_runtime.folder"): STARTS,
    ("setup/serve.py", "chitragupta.core.webapp_runtime.serving"): STARTS,
    ("_executor.py", "chitragupta.core.results.slow"): VERBS,
    ("_routes/_reads.py", "chitragupta.core.results.slow"): VERBS,
    ("_routes/_reads.py", "chitragupta.core.results.verb_of"): VERBS,
    ("_routes/hand_reads.py", "chitragupta.core.results.verb_of"): VERBS,
    ("_routes/_writes.py", "chitragupta.core.results.slow"): VERBS,
    ("_routes/_writes.py", "chitragupta.core.results.unprinted"): VERBS,
    ("_app.py", "chitragupta.core.version.version"): PURE,
    ("_app.py", "chitragupta.core.printable.printable"): PURE,
    ("_refusals.py", "chitragupta.core.results.refusal_document"): PURE,
    ("_refusals.py", "chitragupta.core.failures.explained"): PURE,
    ("_launch.py", "chitragupta.core.webapp_runtime.folder"): RUNTIME,
    ("_launch.py", "chitragupta.core.progname.prog_for_command"): PURE,
    ("_launch.py", "chitragupta.core._atomic_write.temp_sibling"): RUNTIME,
    ("_launch.py", "chitragupta.core.webapp_runtime.read_server"): RUNTIME,
    ("_paths.py", "chitragupta.core.policy.scope.draft_problem"): PURE,
    ("_paths.py", "chitragupta.core.config.resolves_inside"): CONTAINMENT,
    ("_routes/_reads.py", "chitragupta.core.results.printed"): PURE,
    ("_routes/picks.py", "chitragupta.core.results.printed"): PURE,
    ("_jobs_job.py", "chitragupta.core.clock.utc_now"): PURE,
    ("_routes/_authored.py", "chitragupta.core.draft.dossier.dossier_dir"): AUTHORED,
    ("_routes/_authored.py", "chitragupta.core.draft.citation_gate.build_gate"): AUTHORED,
    ("_routes/_authored.py", "chitragupta.core.fingerprint.fingerprint"): AUTHORED,
    ("_routes/_authored.py", "chitragupta.core.journal.refuse_in_flight"): AUTHORED,
    (
        "_routes/_authored.py",
        "chitragupta.core.draft.dossier._rollback.take_webapp_snapshot",
    ): AUTHORED,
    ("_routes/book_authored.py", "chitragupta.core.draft.unit.draft_path"): AUTHORED,
    (
        "_routes/book_authored.py",
        "chitragupta.core.draft.citation_gate.extract_citekeys_for",
    ): AUTHORED,
    ("_routes/book_authored.py", "chitragupta.core.draft.spec.spec_path"): AUTHORED,
    ("_routes/book_authored.py", "chitragupta.core.draft.spec.signoff_path"): AUTHORED,
    ("_routes/book_authored.py", "chitragupta.core.draft.unit.record_path"): AUTHORED,
    ("_routes/book_authored.py", "chitragupta.core.draft.unit.recorded_sources"): AUTHORED,
    ("_routes/book_authored.py", "chitragupta.core.config.PROJECT_ROOT.resolve"): AUTHORED,
    ("_routes/book_authored.py", "chitragupta.core.draft.spec._read.read_parsed"): AUTHORED,
    ("_routes/book_authored.py", "chitragupta.core.draft.spec._align.chapter_draft"): AUTHORED,
    ("_routes/book_authored.py", "chitragupta.core.draft.spec._align.chapters"): AUTHORED,
    ("_routes/book_authored.py", "chitragupta.core.draft.dossier.dossier_dir"): AUTHORED,
    ("_routes/draft_authored.py", "chitragupta.core.draft.dossier._rollback.plan_rollback"): (
        AUTHORED
    ),
    ("_routes/project_authored.py", "chitragupta.core.draft.dossier.archive.restore"): AUTHORED,
    (
        "_routes/project_authored.py",
        "chitragupta.core.draft.dossier.archive.a_draft",
    ): PURE,
    ("_routes/project_authored.py", "chitragupta.core.printable.printable"): PURE,
    (
        "_routes/project_authored.py",
        "chitragupta.core.draft.dossier.archive.will_save",
    ): PURE,
    (
        "_routes/project_authored.py",
        "chitragupta.core.draft.dossier.archive.restore_targets",
    ): AUTHORED,
    ("_routes/project_authored.py", "chitragupta.core.config.DRAFTS_DIR.resolve"): AUTHORED,
    ("_routes/project_authored.py", "chitragupta.core.figure._layout.layout_names"): CHOICES,
    (
        "_routes/project_authored.py",
        "chitragupta.core.review.agenda._accept.accepted_path",
    ): AUTHORED,
    ("_routes/project_authored.py", "chitragupta.core.review.report_path"): AUTHORED,
    ("_routes/review_writes.py", "chitragupta.core.review.uncited_cards.filed_genre"): REFILED,
    ("_routes/review_writes.py", "chitragupta.core.review.filed_formats"): REFILED,
    ("_routes/project_authored.py", "chitragupta.core.draft.tldr.sidecar_path"): AUTHORED,
    ("_routes/style_authored.py", "chitragupta.core.draft.style.actions.plan_style_fix"): AUTHORED,
    ("_routes/style_authored.py", "chitragupta.core.draft.style.edits.applied"): PURE,
    ("_routes/style_authored.py", "chitragupta.core.draft.style.occurrences.sentence_at"): PURE,
    ("_routes/style_authored.py", "chitragupta.core.draft.style.notes.note_places"): AUTHORED,
    (
        "_routes/style_authored.py",
        "chitragupta.core.draft.style.example_papers.spelled",
    ): PURE,
    ("_routes/declare_authored.py", "chitragupta.core.draft.authorship.planned"): AUTHORED,
    ("_routes/declare_authored.py", "chitragupta.core.draft.authorship.run_open"): AUTHORED,
    ("_routes/declare_authored.py", "chitragupta.core.draft.authorship.decided_by"): AUTHORED,
    (
        "_routes/declare_authored.py",
        "chitragupta.core.wording.counted",
    ): PURE,
    ("_routes/init_draft_authored.py", "chitragupta.core.draft.dossier.dossier_dir"): AUTHORED,
    ("_routes/init_draft_authored.py", "chitragupta.core.draft.dossier.recorded_genre"): AUTHORED,
    ("_routes/project_authored.py", "chitragupta.core.draft.dossier.draft_relpath"): PURE,
    (
        "_routes/draft_said.py",
        "chitragupta.core.draft.dossier._versions_commands.check_label",
    ): AUTHORED,
    (
        "_routes/draft_said.py",
        "chitragupta.core.draft.dossier._versions_commands.unchanged_since",
    ): AUTHORED,
    (
        "_routes/draft_said.py",
        "chitragupta.core.draft.dossier._versions_commands.unchanged_words",
    ): PURE,
    (
        "_routes/draft_authored.py",
        "chitragupta.core.draft.dossier._versions_commands.compared_files",
    ): AUTHORED,
    ("_routes/draft_said.py", "chitragupta.core.draft.references.plan_references"): AUTHORED,
    ("_routes/draft_said.py", "chitragupta.core.draft.references.papers_cited"): PURE,
    (
        "_routes/draft_said.py",
        "chitragupta.core.markup.structure.is_reference_title",
    ): PURE,
    ("_routes/draft_said.py", "chitragupta.core.draft.dossier._language.check_language"): PURE,
    ("_routes/draft_authored.py", "chitragupta.core.policy.scope.draft_problem"): PURE,
    ("_routes/draft_authored.py", "chitragupta.core.draft.dossier._skeleton.outline_of"): AUTHORED,
    ("_routes/draft_authored.py", "chitragupta.core.draft.dossier.draft_relpath"): PURE,
    ("_routes/draft_authored.py", "chitragupta.core.draft.dossier._skeleton.EXISTS.format"): PURE,
    ("_routes/draft_text.py", "chitragupta.core.draft.dossier._stage.stage_of_draft"): SAVED,
    ("_routes/draft_text.py", "chitragupta.core.draft.draft_title.draft_title"): SAVED,
    ("_routes/skeleton_keep.py", "chitragupta.core.draft.dossier._stage.save_edited"): KEPT,
    ("_routes/skeleton_authored.py", "chitragupta.core.draft.dossier._stage.check_plannable"): (
        AUTHORED
    ),
    (
        "_routes/skeleton_authored.py",
        "chitragupta.core.draft.dossier._outline_rename.plan_rename",
    ): AUTHORED,
    ("_routes/skeleton_authored.py", "chitragupta.core.draft.dossier._outline_drop.plan_drop"): (
        AUTHORED
    ),
    ("_routes/draft_text.py", "chitragupta.core._atomic_write.write_atomically"): SAVED,
    ("_routes/draft_text.py", "chitragupta.core.journal.read_held"): SAVED,
    ("_routes/draft_text.py", "chitragupta.core.journal.refuse_in_flight"): SAVED,
    ("_routes/draft_text.py", "chitragupta.core.draft.dossier.dossier_dir"): SAVED,
    (
        "_routes/draft_text.py",
        "chitragupta.core.draft.dossier._rollback.take_webapp_snapshot",
    ): SAVED,
    ("_routes/draft_text.py", "chitragupta.core.draft.citation_gate.build_gate"): SAVED,
    ("_routes/draft_text.py", "chitragupta.core.draft.authorship.saved"): SAVED,
    ("_routes/draft_text.py", "chitragupta.core.draft.revision_log.log_accepted"): SAVED,
    ("_routes/draft_text.py", "chitragupta.core.draft.style.fixed.record_saved"): SAVED,
    ("_routes/draft_text.py", "chitragupta.core.text_digest.file_digest"): SAVED,
    ("_routes/draft_text.py", "chitragupta.core.events.sink"): SAVED,
    ("_routes/draft_text.py", "chitragupta.core.failures.as_read_text"): SAVED,
    ("_routes/dossier_file.py", "chitragupta.core._atomic_write.write_atomically"): DOSSIER_SAVED,
    ("_routes/dossier_file.py", "chitragupta.core.failures.as_read_text"): DOSSIER_SAVED,
    ("_routes/dossier_file.py", "chitragupta.core.journal.read_held"): DOSSIER_SAVED,
    ("_routes/dossier_file.py", "chitragupta.core.journal.refuse_in_flight"): DOSSIER_SAVED,
    (
        "_routes/dossier_file.py",
        "chitragupta.core.draft.dossier._rollback.take_webapp_snapshot",
    ): DOSSIER_SAVED,
    ("_routes/dossier_file.py", "chitragupta.core.draft.dossier.dossier_dir"): DOSSIER_SAVED,
    ("_routes/dossier_file.py", "chitragupta.core.draft.dossier.draft_relpath"): DOSSIER_SAVED,
    ("_routes/profile_cards.py", "chitragupta.core.profile.parse"): CARDS,
    ("_routes/profile_cards.py", "chitragupta.core.profile.cards.held"): AUTHORED,
    ("_routes/profile_cards.py", "chitragupta.core.profile.cards.exact"): AUTHORED,
    ("_routes/profile_cards.py", "chitragupta.core.profile.cards.free"): AUTHORED,
    ("_routes/profile_cards.py", "chitragupta.core.profile.cards.own"): AUTHORED,
    ("_routes/profile_cards.py", "chitragupta.core.profile.cards.save"): CARDS,
    ("_routes/reader_known.py", "chitragupta.core.profile.cards.labels"): AUTHORED,
    ("_routes/reader_known.py", "chitragupta.core.profile.cards.usable"): AUTHORED,
    ("_routes/reader_known.py", "chitragupta.core.review.report_path"): AUTHORED,
    ("_routes/reader_known.py", "chitragupta.core.review.reader_of.called"): AUTHORED,
    ("_routes/reader_known.py", "chitragupta.core.review.reader.marking.chapter_title"): AUTHORED,
    ("_routes/review_files.py", "chitragupta.core.draft.dossier.draft_relpath"): REVIEW_FILES,
    ("_routes/review_files.py", "chitragupta.core.draft.dossier.build_dossier_list"): REVIEW_FILES,
    ("_routes/review_files.py", "chitragupta.core.review._paths.report_dir"): REVIEW_FILES,
    ("_routes/review_files.py", "chitragupta.core.review._report_files.report_files"): REVIEW_FILES,
    ("_routes/review_files.py", "chitragupta.core.review._report_files.filed"): REVIEW_FILES,
    ("_routes/render_files.py", "chitragupta.core.config.mirrored_dir"): RENDER_FILES,
    ("_routes/render_files.py", "chitragupta.core.mtime.iso_at"): RENDER_FILES,
    ("_routes/render_files.py", "chitragupta.core.failures.explained"): PURE,
    ("_routes/render_files.py", "chitragupta.core.draft.dossier.draft_relpath"): RENDER_FILES,
    ("_routes/render_files.py", "chitragupta.core.draft.rendered_markdown.with_math"): RENDER_FILES,
    ("_routes/render_files.py", "chitragupta.core.draft.citation_gate.is_latex"): RENDER_FILES,
    ("_routes/render_files.py", "chitragupta.core.draft.dossier.dossier_dir"): RENDER_FILES,
    ("_routes/render_files.py", "chitragupta.core.draft.dossier.recorded_genre"): RENDER_FILES,
    (
        "_routes/render_files.py",
        "chitragupta.core.draft.evidence_appendix.genre_emits",
    ): RENDER_FILES,
    (
        "_routes/render_files.py",
        "chitragupta.core.draft.evidence_appendix.newest_source",
    ): RENDER_FILES,
    (
        "_routes/render_files.py",
        "chitragupta.core.draft.evidence_appendix.quoted_spans",
    ): RENDER_FILES,
    (
        "_routes/render_files.py",
        "chitragupta.core.draft.evidence_appendix.appendix_path",
    ): RENDER_FILES,
    (
        "_routes/picks.py",
        "chitragupta.core.draft.dossier._pick_command.build_dossier_pick",
    ): PICKS,
    ("_routes/picks.py", "chitragupta.core.draft.dossier._skeleton.outline_of"): PICKS,
    ("_routes/carry.py", "chitragupta.core.draft.carry.command.build_carry"): CARRIED,
    ("_routes/carry.py", "chitragupta.core.draft.carry.undo.undo_carry"): CARRIED,
    ("_routes/carry.py", "chitragupta.core.draft.carry.listing.carry_records"): CARRIED,
    ("_routes/carry.py", "chitragupta.core.draft.dossier._status.unfinished_carries"): CARRIED,
    ("_routes/query.py", "chitragupta.core.draft.dossier._skeleton.outline_of"): QUERIES,
    ("_routes/query.py", "chitragupta.core.draft.query._collections.named"): QUERIES,
    ("_routes/query.py", "chitragupta.core.draft.query._copy.copied"): QUERIES,
    ("_routes/query.py", "chitragupta.core.draft.query._passages.resolve"): QUERIES,
    ("_routes/query.py", "chitragupta.core.draft.query._send.picked"): QUERIES,
    ("_routes/query.py", "chitragupta.core.draft.query._send.send"): QUERIES,
    ("_routes/query.py", "chitragupta.core.draft.query._store.save"): QUERIES,
    ("_routes/query.py", "chitragupta.core.draft.query.build_query_show"): QUERIES,
    ("_routes/query.py", "chitragupta.core.draft.query.papers_of"): QUERIES,
    ("_routes/query.py", "chitragupta.core.policy.scope.override"): QUERIES,
    ("_routes/feedback.py", "chitragupta.core.review.feedback.place"): FEEDBACK,
    ("agent/_summary.py", "chitragupta.core.draft.query._passages.ref_of"): SUMMARY,
    ("agent/_summary.py", "chitragupta.core.draft.query._store.now"): SUMMARY,
    ("agent/_summary.py", "chitragupta.core.draft.query._summary.check_summary"): SUMMARY,
    ("agent/_summary.py", "chitragupta.core.draft.query._summary.summary_label"): SUMMARY,
    ("agent/_summary.py", "chitragupta.core.draft.query._summary.summary_prompt"): SUMMARY,
    ("_routes/query.py", "chitragupta.core.draft.query._summary.words_range"): SUMMARY,
    ("_routes/rewrite.py", "chitragupta.core.draft.actions.action_of"): REWRITE,
    ("_routes/rewrite.py", "chitragupta.core.fingerprint.fingerprint"): REWRITE,
    ("_routes/rewrite.py", "chitragupta.core.review.feedback.rewrite_place.selected_at"): REWRITE,
    ("_routes/rewrite.py", "chitragupta.core.review.handoff.read_draft"): REWRITE,
    ("agent/_rewrite_rounds.py", "chitragupta.core.review.feedback.rewrite.asked_now"): REWRITE,
    ("agent/_rewrite_rounds.py", "chitragupta.core.review.feedback.rewrite.reply_of"): REWRITE,
    ("agent/_reading_state.py", "chitragupta.core.policy.lines.command"): POLICY,
    ("agent/_reading_state.py", "chitragupta.core.policy.lines.entry"): POLICY,
    ("agent/_reading_state.py", "chitragupta.core.policy.spelling.untrailed"): POLICY,
    ("agent/_reading_state.py", "chitragupta.core.policy.sequence.split"): POLICY,
    ("agent/_reading_state.py", "chitragupta.core.policy.reading.asked"): POLICY,
    ("agent/_reading.py", "chitragupta.core.policy.sequence.split"): POLICY,
    ("agent/_reading.py", "chitragupta.core.clock.utc_instant"): PURE,
    ("agent/_feedback.py", "chitragupta.core.policy.scope.draft_problem"): FEEDBACK,
    ("agent/_feedback.py", "chitragupta.core.review.feedback.check"): FEEDBACK,
    ("agent/_feedback.py", "chitragupta.core.review.feedback.asked_of"): FEEDBACK,
    ("agent/_feedback.py", "chitragupta.core.draft.authorship.run_now"): FEEDBACK,
    ("_executor.py", "chitragupta.core.journal.recover"): STARTED,
    ("_executor.py", "chitragupta.core.journal.findings"): STARTED,
    ("_executor.py", "chitragupta.core.draft.dossier.archive.name.sweep_uploads"): STARTED,
    (
        "_routes/backup_upload.py",
        "chitragupta.core.draft.dossier.archive.name.upload_holder",
    ): PURE,
    ("_routes/output_files.py", "chitragupta.core.config.PROJECT_ROOT.resolve"): CONTAINMENT,
    (
        "_routes/output_files.py",
        "chitragupta.core.draft.dossier.archive.name.names_a_backup",
    ): CONTAINMENT,
    (
        "_routes/draft_writes.py",
        "chitragupta.core.draft.dossier.archive.name.free_archive_name",
    ): NAMED,
    (
        "_routes/draft_writes.py",
        "chitragupta.core.draft.render_output._csl.names_a_style",
    ): ABSENT,
    ("_routes/project_reads.py", "chitragupta.core.figure._layout.layout_names"): CHOICES,
    ("agent/_approval.py", "chitragupta.core.policy.lines.plain"): PURE,
    ("agent/_approval.py", "chitragupta.core.policy.lines.module_form"): PURE,
    ("agent/_approval.py", "chitragupta.core.policy.cards.why"): PURE,
    ("agent/_turn_marks.py", "chitragupta.core.tokens.log_size"): TOKEN_OFFSET,
    ("agent/_approval.py", "chitragupta.core.security_log.call"): PURE,
    ("agent/_approvals.py", "chitragupta.core.security_log.write"): RUNTIME,
    ("agent/_claude_messages.py", "chitragupta.core.policy.claude_calls.action"): POLICY,
    ("agent/_claude_messages.py", "chitragupta.core.policy.claude_calls.as_text"): PURE,
    ("agent/_codex_values.py", "chitragupta.core.policy.claude_calls.as_text"): PURE,
    ("agent/_codex_start.py", "chitragupta.core.version.version"): PURE,
    ("agent/_opencode_hook.py", "chitragupta.core.policy.opencode_calls.actions"): HOOK,
    ("agent/_opencode_items.py", "chitragupta.core.policy.opencode_calls.actions"): POLICY,
    ("agent/_opencode_messages.py", "chitragupta.core.policy.opencode_calls.actions"): POLICY,
    ("agent/claude.py", "chitragupta.core.terminal_profile.quoted"): PURE,
    ("agent/opencode_home.py", "chitragupta.core.agent_layout.person_data"): STARTUP,
    ("agent/opencode_home.py", "chitragupta.core.agent_layout.person_config"): STARTUP,
    ("agent/_opencode_hook.py", "chitragupta.core.policy.several.decide_quoted"): HOOK,
    ("agent/_opencode_hook.py", "chitragupta.core.policy.scope.load"): HOOK,
    ("agent/_signoff.py", "chitragupta.core.policy.cards.sign_off_subject"): PURE,
    ("agent/_signoff.py", "chitragupta.core.policy.cards.sign_off_card"): PURE,
    ("agent/_signoff.py", "chitragupta.core.draft.spec.digest"): PURE,
    ("agent/_signoff.py", "chitragupta.core.draft.spec.spec_path"): SIGN_OFF,
    ("agent/_signoff.py", "chitragupta.core.draft.unit.draft_path"): SIGN_OFF,
    ("agent/draft_watch.py", "chitragupta.core.draft.citation_gate.build_gate"): WATCHED,
    ("agent/draft_watch.py", "chitragupta.core.draft.citation_gate.gate_verdict"): PURE,
    ("agent/harness.py", "chitragupta.core.launcher_configs.harnesses"): STARTUP,
    ("agent/harness.py", "chitragupta.core.programs.resolve_program"): STARTUP,
    ("agent/routes.py", "chitragupta.core.policy.scope.draft_problem"): PURE,
    ("agent/scope_files.py", "chitragupta.core._atomic_write.temp_sibling"): RUNTIME,
    ("agent/scope_files.py", "chitragupta.core.policy.scope.parse"): PURE,
    ("drafts.py", "chitragupta.core.results.printed"): PURE,
    ("drafts.py", "chitragupta.core.draft.dossier.draft_relpath"): PURE,
    ("drafts.py", "chitragupta.core.draft.spec._pipeline.book_tex"): PURE,
    ("paper.py", "chitragupta.core.results.printed"): PURE,
    ("serve.py", "chitragupta.core.agent_layout.layout"): STARTUP,
    ("serve.py", "chitragupta.core.config.discover_project_root"): STARTUP,
    ("serve.py", "chitragupta.core.webapp_build.missing_build_message"): STARTUP,
    ("serve.py", "chitragupta.core.policy.guard.refuse_always"): STARTUP,
    ("serve.py", "chitragupta.core.webapp_runtime.serving"): RUNTIME,
    ("serve.py", "chitragupta.core.webapp_runtime.folder"): RUNTIME,
}


def _imported(tree: ast.Module) -> dict[str, str]:
    names = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module and not node.level:
            for alias in node.names:
                names[alias.asname or alias.name] = f"{node.module}.{alias.name}"
        elif isinstance(node, ast.Import):
            for alias in node.names:
                bound = alias.asname or alias.name.split(".")[0]
                names[bound] = alias.name if alias.asname else bound
    return names


def _dotted(node: ast.expr, names: dict[str, str]) -> str | None:
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if not isinstance(node, ast.Name) or node.id not in names:
        return None
    return ".".join([names[node.id], *reversed(parts)])


def _resolved(dotted: str):
    parts = dotted.split(".")
    for cut in range(len(parts), 0, -1):
        try:
            found = importlib.import_module(".".join(parts[:cut]))
        except ImportError:
            continue
        for part in parts[cut:]:
            found = getattr(found, part)
        return found
    raise ImportError(dotted)


def calls(source: str) -> list[tuple[str, int]]:
    tree = ast.parse(source)
    names = _imported(tree)
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            dotted = _dotted(node.func, names)
            if dotted is not None:
                found.append((dotted, node.lineno))
    return found


def core_calls(source: str) -> list[tuple[str, int]]:
    return [
        (dotted, line)
        for dotted, line in calls(source)
        if dotted.startswith(CORE + ".") and not inspect.isclass(_resolved(dotted))
    ]


def working_directory_calls(source: str) -> list[tuple[str, int]]:
    return [(dotted, line) for dotted, line in calls(source) if dotted in WORKING_DIRECTORY]


def _sources():
    for path in sorted(WEBAPP.rglob("*.py")):
        yield path.relative_to(WEBAPP).as_posix(), path.read_text(encoding="utf-8")


def unregistered(relative: str, source: str) -> list[str]:
    return [
        f"{relative}:{line} calls {dotted} off the core executor"
        for dotted, line in core_calls(source)
        if (relative, dotted) not in REGISTER
    ]


def test_every_core_call_in_the_webapp_runs_on_the_executor_or_is_registered():
    problems = [
        problem for relative, source in _sources() for problem in unregistered(relative, source)
    ]
    assert problems == []


def test_every_register_entry_is_still_called():
    called = {
        (relative, dotted) for relative, source in _sources() for dotted, _ in core_calls(source)
    }
    assert set(REGISTER) - called == set()


WORKING_DIRECTORY_REGISTER = {("_paths.py", "os.getcwd"): CONFINED}


def test_no_webapp_module_reads_or_moves_the_working_directory_but_confined():
    found = {
        (relative, dotted)
        for relative, source in _sources()
        for dotted, _ in working_directory_calls(source)
    }
    assert found == set(WORKING_DIRECTORY_REGISTER)


PLANTED_BUILDER = """
from chitragupta.core.corpus.ledger_view import build_ledger
from chitragupta.webapp import _executor


async def fine(request):
    return await _executor.call(request, build_ledger, list_all=True)


async def planted(request):
    return build_ledger(list_all=True)
"""


def test_the_scan_finds_a_builder_called_outside_the_executor():
    assert unregistered("planted.py", PLANTED_BUILDER) == [
        "planted.py:11 calls chitragupta.core.corpus.ledger_view.build_ledger off the core executor"
    ]


def test_the_scan_finds_a_registered_helper_called_from_another_module():
    source = "from chitragupta.core.results import printed\n\nprinted({}, ())\n"
    assert unregistered("drafts.py", source) == []
    assert unregistered("corpus.py", source) == [
        "corpus.py:3 calls chitragupta.core.results.printed off the core executor"
    ]


def test_the_scan_passes_over_a_core_class():
    source = "from chitragupta.core.refusals import UsageRefused\n\nraise UsageRefused('x')\n"
    assert unregistered("planted.py", source) == []


@pytest.mark.parametrize(
    "source, dotted",
    [
        ("import os\n\nos.chdir('/')\n", "os.chdir"),
        ("from os import getcwd\n\ngetcwd()\n", "os.getcwd"),
        ("from pathlib import Path\n\nPath.cwd()\n", "pathlib.Path.cwd"),
        ("import pathlib\n\npathlib.Path.cwd()\n", "pathlib.Path.cwd"),
    ],
)
def test_the_scan_finds_a_planted_working_directory_call(source, dotted):
    assert working_directory_calls(source) == [(dotted, 3)]
