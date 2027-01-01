import ast

import pytest

from chitragupta.core.policy import rows
from tests.conftest import REPO_ROOT
from tests.policy_rows import numbers

CORE = REPO_ROOT / "chitragupta" / "core"

ATTRIBUTES = frozenset(
    {"write_text", "write_bytes", "unlink", "mkdir", "touch", "rename", "rmdir", "executescript"}
)
MODULE_CALLS = frozenset(
    {
        ("os", "replace"),
        ("os", "rename"),
        ("os", "remove"),
        ("os", "unlink"),
        ("os", "makedirs"),
        ("os", "mkdir"),
        ("os", "rmdir"),
        ("os", "open"),
        ("shutil", "copy"),
        ("shutil", "copy2"),
        ("shutil", "copyfile"),
        ("shutil", "copytree"),
        ("shutil", "copyfileobj"),
        ("shutil", "move"),
        ("shutil", "rmtree"),
    }
)
SQL_WRITES = ("insert", "update", "delete", "create", "drop", "replace", "alter")
WRITE_MODES = frozenset("wax+")

SYNC = ("corpus sync", "corpus sync --reparse", "corpus sync --remove-stale")
REPORTS = (
    "review provenance",
    "review verbatim scan --write",
    "review coverage --write",
    "review synthesis --write",
    "review figure --write",
    "review uncited --write",
    "review quotation --write",
    "review support --write",
    "review union --write",
    "review agenda",
    "review agenda --baseline",
    "review digest",
    "review digest --baseline",
    "review reader",
)
RENDERS = ("draft evidence", "draft render", "draft diff --format", *REPORTS)
CATEGORIES = frozenset(
    {
        "cache",
        "gate-seen",
        "temp",
        "lock",
        "guard",
        "read",
        "person",
        "security-log",
        "token-log",
        "journal",
        "authorship",
    }
)

REGISTER = {
    "_atomic_write.py::write_atomically": (
        *SYNC,
        "draft registry build --glossary --notation --index --solutions",
        "draft registry index",
        "enrich",
        "figure sync",
        "figure look",
        "figure look --draft",
        "draft style fix",
        "draft style dismiss",
        "draft style restore",
        "draft book assemble",
        "draft preferences accept",
        "draft preferences decline",
        "draft preferences remove",
    ),
    "_atomic_write.py::write_authored": (
        "draft tldr write",
        "draft unit accept",
        "draft unit accept-many",
        "draft spec sign",
    ),
    "corpus/discover/__init__.py::_topic_view": ("corpus discover --out",),
    "corpus/enrich/_docling_cache.py::_save_cache": ("enrich",),
    "corpus/enrich/_docling_crops.py::_clear_artifacts_dir": ("enrich",),
    "corpus/enrich/_docling_crops.py::write_picture_crops": ("enrich",),
    "corpus/enrich/_docling_document.py::_write_parse_outputs": ("enrich",),
    "corpus/enrich/_docling_document.py::parse_doc": ("enrich",),
    "corpus/enrich/_docling_figures.py::_inject_image_refs": ("enrich",),
    "corpus/enrich/_docling_figures.py::write_figure_outputs": ("enrich",),
    "corpus/enrich/_docling_reuse.py::_reuse_corpus_parse": ("enrich",),
    "corpus/enrich/doc_vectors.py::_save_embed_cache": ("enrich",),
    "corpus/enrich/embed_text.py::get_text": ("enrich",),
    "corpus/enrich/keyword_extract.py::write_keywords": ("enrich",),
    "corpus/enrich/topic_converge.py::run_topic_converge": ("enrich",),
    "corpus/enrich/topic_graph.py::run_topic_graph": ("enrich",),
    "corpus/enrich/topic_model.py::run_topic_model": ("enrich",),
    "corpus/enrich/topic_seeding.py::run_topic_seeding": ("enrich",),
    "corpus/ledger.py::_migrate": SYNC,
    "corpus/ledger.py::connect": SYNC,
    "corpus/ledger.py::mark_parse_failed": SYNC,
    "corpus/ledger.py::prune_missing": ("corpus sync --remove-stale",),
    "corpus/ledger_upsert.py::upsert_reference": SYNC,
    "corpus/logging_setup.py::configure": (*SYNC, "enrich"),
    "corpus/pdf_split/_dispatch.py::Dispatch.__init__": "temp",
    "corpus/pdf_split/_dispatch.py::Dispatch._give_up": "temp",
    "corpus/pdf_split/_dispatch.py::Dispatch.close": "temp",
    "corpus/pdf_split/_dispatch.py::Dispatch.land": "temp",
    "corpus/pdf_split/_piece.py::_parse": "temp",
    "corpus/pdf_text/__init__.py::extract_text": SYNC,
    "corpus/sync_renames.py::record": SYNC,
    "corpus/retrieval/_json_cache.py::MemoisedJson.save": "cache",
    "corpus/passages/_sidecar.py::write_sidecar": SYNC,
    "corpus/passages/_sidecar.py::clear_sidecar": SYNC,
    "corpus/passages/_sidecar.py::clear_enrichment_sidecar": SYNC,
    "draft/book/_compose.py::_copied": ("draft book assemble",),
    "draft/book/_compose.py::compose": ("draft book assemble",),
    "draft/book/_files.py::clear_pdfs": ("draft book assemble",),
    "draft/book/_formats.py::formats": ("draft book assemble",),
    "draft/book/_fragments.py::_convert": ("draft book assemble",),
    "draft/book/_fragments.py::_labelled": ("draft book assemble",),
    "draft/book/_fragments.py::_section_labelled": ("draft book assemble",),
    "draft/book/_fragments.py::_still_accepted": ("draft book assemble",),
    "draft/book/_fragments.py::convert_all": ("draft book assemble",),
    "draft/book/_pdf.py::build": ("draft book assemble",),
    "draft/book/_registries.py::build_pages": ("draft book assemble",),
    "draft/book/_run.py::build_book_assemble": ("draft book assemble",),
    "draft/book/_split.py::_cut": ("draft book assemble",),
    "draft/book/_split.py::split": ("draft book assemble",),
    "draft/authorship/_record.py::_Recorder.commit": "authorship",
    "draft/authorship/_record.py::saved": "authorship",
    "draft/authorship/_record.py::saved.work": "authorship",
    "draft/authorship/_store.py::commit": "authorship",
    "draft/authorship/_store.py::write_open": "authorship",
    "draft/dossier/_acronyms.py::apply_suggestions": ("draft dossier acronyms-suggest --apply",),
    "draft/dossier/archive/__init__.py::export": ("draft dossier export",),
    "draft/dossier/archive/_authorship.py::unpack": ("draft dossier restore --force",),
    "draft/dossier/archive/name.py::_claimed": "person",
    "draft/dossier/archive/name.py::keep_upload": "person",
    "draft/dossier/archive/name.py::sweep_uploads": "temp",
    "draft/dossier/archive/_write.py::held_for": (
        "draft dossier export",
        "draft dossier restore --force",
    ),
    "draft/dossier/archive/_write.py::packed": (
        "draft dossier export",
        "draft dossier restore --force",
    ),
    "draft/dossier/_create.py::init": ("draft dossier init", "draft dossier init --outline"),
    "draft/new_draft/_create.py::_claim": (
        "draft dossier init --title",
        "draft dossier init --style-like",
    ),
    "draft/new_draft/_create.py::_claim_dossier": (
        "draft dossier init --title",
        "draft dossier init --style-like",
    ),
    "draft/new_draft/_create.py::_claim_draft": (
        "draft dossier init --title",
        "draft dossier init --style-like",
    ),
    "draft/new_draft/_create.py::_note_topic": (
        "draft dossier init --title",
        "draft dossier init --style-like",
    ),
    "draft/new_draft/_create.py::_undo": (
        "draft dossier init --title",
        "draft dossier init --style-like",
    ),
    "draft/new_draft/_create.py::create": (
        "draft dossier init --title",
        "draft dossier init --style-like",
    ),
    "draft/dossier/discover/_filters.py::_hits": "temp",
    "draft/dossier/discover/_filters.py::_pairs": "temp",
    "draft/dossier/discover/_filters.py::choose": "temp",
    "draft/dossier/discover/_index.py::_fts5_available": "temp",
    "draft/dossier/discover/_index.py::open_index": "temp",
    "draft/dossier/_renames.py::_write_all": ("draft dossier apply-renames",),
    "draft/dossier/_renames.py::_log": ("draft dossier apply-renames",),
    "draft/dossier/_retrieval.py::log_retrieval": (
        "draft retrieve search --log",
        "draft retrieve evidence --log",
    ),
    "draft/dossier/_retrieval.py::append_revision": (
        "draft dossier mark-revision",
        "draft dossier snapshot",
    ),
    "draft/dossier/_runs.py::_delete_old": "authorship",
    "draft/dossier/_versions.py::_claimed": ("draft dossier snapshot",),
    "draft/dossier/_versions.py::_copy_dossier": "person",
    "draft/dossier/_versions.py::_place": ("draft dossier snapshot",),
    "draft/dossier/_versions.py::_sweep": ("draft dossier snapshot",),
    "draft/dossier/_versions.py::_write": ("draft dossier snapshot",),
    "draft/draft_diff/_command.py::_write_report": ("draft diff", "draft diff --format"),
    "draft/draft_diff/_command.py::_redline_pdf": ("draft diff --format",),
    "draft/draft_diff/_redline.py::_write_diff": ("draft diff --format",),
    "draft/draft_diff/_redline.py::_compile": ("draft diff --format",),
    "draft/draft_diff/_redline.py::_bibliography_as_patched": ("draft diff --format",),
    "draft/draft_diff/_redline.py::redline": ("draft diff --format",),
    "draft/draft_diff/_sides.py::_write_side": ("draft diff", "draft diff --format"),
    "draft/gate_liveness.py::_write": "gate-seen",
    "draft/references.py::write_numbered": ("draft render",),
    "draft/registry/_index_finish.py::_upmendex": ("draft registry index",),
    "draft/registry/_index_finish.py::finish": ("draft registry index",),
    "draft/registry/_markdown.py::write": (
        "draft registry build",
        "draft registry build --glossary --notation --index --solutions",
    ),
    "draft/registry/_pages.py::write": ("draft registry index",),
    "draft/registry/_pages.py::write_or_remove": (
        "draft registry build --glossary --notation --index --solutions",
    ),
    "draft/render_output/__init__.py::render": RENDERS,
    "draft/render_output/__init__.py::_split_solutions": RENDERS,
    "draft/render_output/__init__.py::_with_solution_marks": RENDERS,
    "draft/render_output/_assets.py::_copy_beside": RENDERS,
    "draft/_versioned_json.py::write": (
        "draft actions save",
        "draft actions delete",
        "draft preferences accept",
        "draft preferences decline",
        "draft preferences remove",
        "draft query run --save",
        "draft query summary",
    ),
    "draft/_moved.py::delete_old": (
        "draft style-notes write",
        "draft actions save",
        "draft actions delete",
    ),
    "draft/query/_store.py::delete": ("draft query delete",),
    "draft/render_output/_assets.py::_copy_book_bibliography": RENDERS,
    "draft/render_output/_citeproc.py::_safe_render_inputs": "temp",
    "draft/render_output/_csl.py::_collapsed_csl": "temp",
    "draft/render_output/_check_blocks.py::pandoc_args": RENDERS,
    "draft/render_output/_floats.py::preamble_args": RENDERS,
    "draft/render_output/_pandoc.py::_refuse_unresolved": RENDERS,
    "draft/render_output/_pandoc.py::_run_pandoc": RENDERS,
    "draft/render_output/_unicode.py::_overlay_header": "temp",
    "draft/render_output/_unicode.py::preamble_files": RENDERS,
    "draft/spec/_commands.py::build_spec_init": ("draft spec init",),
    "draft/spec/_scaffold.py::_copy_once": ("draft spec init",),
    "draft/style/notes.py::write": ("draft style-notes write",),
    "draft/tldr.py::write": ("draft tldr write",),
    "draft/unit/_commands.py::accept_unit": ("draft unit accept", "draft unit accept-many"),
    "draft/evidence_appendix.py::write": ("draft evidence",),
    "figure/_look.py::_failed": ("figure look", "figure look --draft"),
    "figure/_look.py::_build": ("figure look", "figure look --draft"),
    "figure/_look_draft.py::_page": ("figure look --draft",),
    "figure/_look_draft.py::_drop_page": ("figure look --draft",),
    "figure/_look_draft.py::_page_of": ("figure look --draft",),
    "figure/_new.py::_copy": ("figure new",),
    "figure/_new.py::new_figure": ("figure new",),
    "init.py::_copy": ("init",),
    "settings/child.py::run": ("config set", "config wizard"),
    "init.py::_write_one": ("init",),
    "init.py::_write_empty_dir": ("init",),
    "init.py::_settle": ("init",),
    "init.py::_write_data": ("init",),
    "ledger_paths.py::mark_parsed": SYNC,
    "ledger_tables.py::replace_collection_names": SYNC,
    "ledger_tables.py::replace_stale": SYNC,
    "overlap/chroma.py::get_client_and_model": ("enrich",),
    "overlap/_tier_files.py::_atomic_write_json": "cache",
    "overlap/_tier_files.py::_atomic_write_bytes": "cache",
    "overlap/vector_cache.py::_save": "cache",
    "policy/guard.py::_use_once": "guard",
    "policy/scope.py::_regular_text": "read",
    "profile/cards.py::build_card_delete": ("profile card delete",),
    "profile/cards.py::_put": ("profile card copy",),
    "report_staging.py::filing": REPORTS,
    "report_staging.py::staged": REPORTS,
    "report_staging.py::discard": REPORTS,
    "report_staging.py::_file": REPORTS,
    "report_staging.py::_clear_abandoned": REPORTS,
    "review/__init__.py::write_json": REPORTS,
    "review/__init__.py::write": REPORTS,
    "review/handoff.py::taken": ("review feedback", "review reader"),
    "review/handoff.py::discard": "person",
    "review/_run_record.py::write": (
        "review verbatim scan --write",
        "review coverage --write",
        "review support --write",
        "review reader",
    ),
    "review/citation_coverage/_reject.py::reject": ("review coverage --reject",),
    "review/agenda/_accept.py::write": ("review agenda --accept",),
    "tikz/_probe.py::measure": "temp",
    "_file_lock.py::_open": "journal",
    "_file_lock.py::held": "journal",
    "journal/_transaction.py::_Transaction._record_made": "journal",
    "journal/_transaction.py::_Transaction.commit": "journal",
    "journal/_transaction.py::_Transaction.roll_back": "journal",
    "journal/_recovery.py::_forget": "journal",
    "journal/_recovery.py::_rolled_back": "journal",
    "journal/_steps.py::_finish": "journal",
    "journal/_steps.py::_mark_done": "journal",
    "journal/_steps.py::_place_one": "journal",
    "journal/_steps.py::_sync_folder": "journal",
    "journal/_steps.py::_write_file": "journal",
    "runlock.py::pipeline_lock._record_holder": "lock",
    "runlock.py::pipeline_lock.__enter__": "lock",
    "security_log.py::_rotate": "security-log",
    "security_log.py::write": "security-log",
    "tokens/_log.py::append_rows": "token-log",
}

NAMED = frozenset(
    {
        "SCOPE_MD",
        "EVIDENCE_MD",
        "REJECTED_MD",
        "OUTLINE_MD",
        "SECTIONS_MD",
        "STEERING_MD",
        "REVISIONS_MD",
        "RETRIEVAL_MD",
        "STYLE_MD",
        "STYLE_FIXED_MD",
        "STYLE_DISMISSED_MD",
        "FIGURE_CONVENTIONS_MD",
        "SETTLED_JSON",
        "PAPER_MD",
        "MAPPING_FILENAME",
        "SPEC_MD",
    }
)
GUARDS = frozenset({"write_draft_file", "refuse_in_flight", "write_unchanged"})
GUARDED = frozenset(
    {
        "journal/_steps.py::write_unchanged",
        "draft/style/_saved_rows.py::write_rows",
        "draft/authorship/_declare.py::_check",
        "draft/dossier/archive/__init__.py::restore",
        "draft/dossier/_create.py::init",
        "draft/dossier/_figure_conventions.py::switch_on",
        "draft/dossier/_outline_drop.py::build_dossier_drop_pick",
        "draft/dossier/_picks.py::add_pick",
        "draft/dossier/_points_settled.py::record",
        "draft/dossier/_prune.py::prune_evidence",
        "draft/dossier/_renames.py::apply_renames",
        "draft/dossier/_retrieval.py::log_retrieval",
        "draft/dossier/_retrieval.py::mark_revision",
        "draft/revision_log.py::_append",
        "draft/scope_md.py::Held.save",
        "draft/dossier/_rollback.py::_apply",
        "draft/dossier/_sections.py::_sections_citekeys",
        "draft/dossier/_skeleton.py::write_skeleton",
        "draft/dossier/_stage_command.py::build_dossier_stage",
        "draft/dossier/_stage_cuts.py::record_cuts",
        "draft/style/learnt.py::remeasure",
        "draft/dossier/_versions_commands.py::build_dossier_snapshot",
        "draft/query/_send.py::send",
        "draft/references.py::build_references",
        "draft/spec/_edit.py::build_spec_write",
        "draft/spec/_seed.py::_append",
        "draft/style/actions.py::build_style_fix",
        "figure/_new.py::new_figure",
        "figure/_sync.py::sync_file",
        "review/citation_coverage/_reject.py::amend",
        "review/citation_coverage/_reject.py::reject",
        "review/citation_coverage/_reject.py::unreject",
    }
)
UNGUARDED = {
    "draft/new_draft/_create.py::_note_topic": "a new draft: create refuses an existing one",
    "draft/dossier/_renames.py::_log": "its one caller, apply_renames, refuses first",
    "draft/dossier/_retrieval.py::append_revision": (
        "its two callers refuse first, before they take a version"
    ),
    "draft/scope_md.py::put_back": (
        "replaces only what the same command wrote a moment earlier; a refusal there would hide "
        "the error that undid it"
    ),
}
WHOLE = frozenset({"write_atomically", "write_over", "write_authored"})
ATOMIC = {
    "_atomic_write.py::write_over": "shared",
    "_atomic_write.py::write_authored": "shared",
    "draft/tldr.py::write": "authored",
    "draft/unit/_commands.py::accept_unit": "authored",
    "draft/spec/_commands.py::build_spec_sign": "authored",
    "draft/spec/_scaffold.py::stamp_year": "authored",
    "settings/save.py::save": "config",
    "corpus/enrich/doc_vectors.py::_save_embed_cache": "cache",
    "corpus/enrich/topic_converge.py::run_topic_converge": "corpus",
    "corpus/enrich/topic_graph.py::run_topic_graph": "corpus",
    "corpus/enrich/topic_model.py::run_topic_model": "corpus",
    "corpus/pdf_text/_backends.py::_write_parsed": "corpus",
    "corpus/passages/_sidecar.py::write_sidecar": "cache",
    "corpus/retrieval/_json_cache.py::MemoisedJson.save": "cache",
    "draft/_versioned_json.py::write": "style and query stores",
    "draft/style/notes.py::write": "style store",
    "draft/style/spelling/words.py::_save": "style store",
    "draft/authorship/_record.py::saved.work": "authorship",
    "draft/authorship/_shared.py::write_git_files": "authorship",
    "draft/authorship/_shared.py::join_lines": "authorship",
    "draft/authorship/_store.py::commit": "authorship",
    "draft/authorship/_store.py::write_open": "authorship",
    "draft/book/_status.py::Status.flush": "book build",
    "draft/dossier/archive/_authorship.py::_keep": "authorship",
    "draft/registry/_pages.py::write": "registry page",
    "draft/scope_md.py::put_back": "unguarded",
    "draft/spec/_edit.py::keep_signed_text": "sign-off copy",
    "figure/_look.py::_build": "figure look",
    "figure/_look_draft.py::_page": "figure look",
    "init.py::_settle": "project scaffold",
    "overlap/_tier_files.py::_atomic_write_bytes": "cache",
    "overlap/vector_cache.py::_save": "cache",
    "overlap/_tier_files.py::_atomic_write_json": "cache",
    "profile/cards.py::_put": "reader card",
    "review/__init__.py::write_json": "report",
    "review/__init__.py::write": "report",
    "review/_run_record.py::write": "report",
    "review/agenda/_accept.py::write": "report",
}


GENERATES = frozenset(
    {
        "corpus discover --out",
        "enrich",
        "draft book assemble",
        "draft registry build",
        "draft registry build --glossary --notation --index --solutions",
        "draft registry index",
        "figure look",
        "figure look --draft",
        "draft diff",
        *RENDERS,
    }
)
MACHINE = frozenset({"temp", "lock", "gate-seen", "journal"})
IN_PLACE = {
    "_atomic_write.py::write_atomically": "the temp sibling",
    "draft/dossier/_create.py::init": "a new file from a template",
    "draft/dossier/_renames.py::_write_all": "temp siblings, each moved into place",
    "draft/dossier/_versions.py::_copy_dossier": "a staged snapshot, moved into place whole",
    "draft/dossier/_versions.py::_write": "a staged snapshot, moved into place whole",
    "draft/dossier/archive/_write.py::packed": "a staged archive, moved into place whole",
    "draft/new_draft/_create.py::_note_topic": "a new dossier, removed when any step fails",
    "draft/new_draft/_create.py::create": "a new dossier, removed when any step fails",
    "draft/spec/_commands.py::build_spec_init": "a new file from a template",
    "draft/spec/_scaffold.py::_copy_once": "a new file from a shipped one",
    "init.py::_copy": "a shipped file",
    "init.py::_write_data": "a shipped file",
    "settings/child.py::run": "a temporary folder",
}


def _mode(call):
    for keyword in call.keywords:
        if keyword.arg == "mode":
            found = keyword.value
            return found.value if isinstance(found, ast.Constant) else "w"
    at = 1 if isinstance(call.func, ast.Name) or _named(call.func, "tarfile") else 0
    if len(call.args) <= at:
        return "r"
    found = call.args[at]
    return found.value if isinstance(found, ast.Constant) else "w"


def _named(node, module):
    return (
        isinstance(node, ast.Attribute)
        and isinstance(node.value, ast.Name)
        and (node.value.id == module)
    )


def _sql(call):
    first = call.args[0] if call.args else None
    if isinstance(first, ast.JoinedStr):
        first = first.values[0] if first.values else None
    text = first.value if isinstance(first, ast.Constant) else None
    if not isinstance(text, str):
        return False
    statement = text.strip().lower()
    return statement.startswith(SQL_WRITES) or (statement.startswith("pragma") and "=" in statement)


def _writes(call):
    func = call.func
    if isinstance(func, ast.Name):
        return func.id == "open" and bool(WRITE_MODES & set(str(_mode(call))))
    if not isinstance(func, ast.Attribute):
        return False
    if func.attr in ATTRIBUTES:
        return True
    if isinstance(func.value, ast.Name) and (func.value.id, func.attr) in MODULE_CALLS:
        return True
    if func.attr in ("execute", "executemany"):
        return _sql(call)
    return func.attr == "open" and bool(WRITE_MODES & set(str(_mode(call))))


class _Scoped(ast.NodeVisitor):
    def _nested(self, node):
        self.scope.append(node.name)
        self.generic_visit(node)
        self.scope.pop()

    visit_FunctionDef = visit_AsyncFunctionDef = visit_ClassDef = _nested


class _Sites(_Scoped):
    def __init__(self, sees):
        self.sees = sees
        self.scope = []
        self.found = set()

    def visit_Call(self, node):
        if self.sees(node):
            self.found.add(".".join(self.scope) or "<module>")
        self.generic_visit(node)


def _sites_in(name, source, sees=_writes):
    visitor = _Sites(sees)
    visitor.visit(ast.parse(source))
    return {f"{name}::{function}" for function in visitor.found}


def _census(sees=_writes):
    found = set()
    for path in sorted(CORE.rglob("*.py")):
        name = path.relative_to(CORE).as_posix()
        found |= _sites_in(name, path.read_text(encoding="utf-8"), sees)
    return found


def test_every_function_holding_a_write_primitive_is_on_the_register():
    found = _census()
    assert sorted(found - set(REGISTER)) == []
    assert sorted(set(REGISTER) - found) == []


@pytest.mark.parametrize("site, reached", sorted(REGISTER.items()))
def test_each_register_line_names_write_rows_or_a_category(site, reached):
    if isinstance(reached, str):
        assert reached in CATEGORIES
        return
    assert reached and all(rows.BY_NUMBER[number].tier != 1 for number in numbers(*reached))


@pytest.mark.parametrize(
    "source",
    [
        "def f(p):\n    p.write_text('x')\n",
        "def f(p):\n    p.write_bytes(b'')\n",
        "def f(p):\n    p.unlink()\n",
        "def f(p):\n    p.mkdir()\n",
        "def f(p):\n    p.touch()\n",
        "def f(p, q):\n    p.rename(q)\n",
        "def f(p):\n    open(p, 'w')\n",
        "def f(p):\n    open(p, mode='ab')\n",
        "def f(p):\n    p.open('r+')\n",
        "def f(p, q):\n    os.replace(p, q)\n",
        "def f(p, q):\n    os.rename(p, q)\n",
        "def f(p):\n    os.remove(p)\n",
        "def f(p):\n    os.open(p, 1)\n",
        "def f(p, q):\n    shutil.copyfile(p, q)\n",
        "def f(p, q):\n    shutil.move(p, q)\n",
        "def f(p):\n    shutil.rmtree(p)\n",
        "def f(p):\n    tarfile.open(p, 'w:gz')\n",
        "def f(c):\n    c.execute('INSERT INTO t VALUES (1)')\n",
        "def f(c, t):\n    c.execute(f'DELETE FROM {t}')\n",
        "def f(c, n):\n    c.execute(f'PRAGMA user_version = {n}')\n",
        "def f(c):\n    c.executescript('x')\n",
        "def f(p, m):\n    open(p, mode=m)\n",
        "def f(p, m):\n    p.open(m)\n",
    ],
)
def test_an_unregistered_write_site_fails_the_census(source):
    assert _sites_in("new.py", source) == {"new.py::f"}
    assert "new.py::f" not in REGISTER


@pytest.mark.parametrize(
    "source",
    [
        "def f(p):\n    open(p)\n",
        "def f(p):\n    open(p, 'rb')\n",
        "def f(p):\n    p.open()\n",
        "def f(p):\n    tarfile.open(p)\n",
        "def f(c):\n    c.execute('SELECT 1')\n",
        "def f(c):\n    c.execute('PRAGMA user_version')\n",
        "def f(c, q):\n    c.execute(q)\n",
        "def f(p):\n    p.read_text()\n",
        "def f(s):\n    s.replace('a', 'b')\n",
    ],
)
def test_a_read_is_not_a_write_site(source):
    assert _sites_in("new.py", source) == set()


def test_a_write_at_module_level_and_in_a_method_is_named_by_its_scope():
    source = "Path('x').mkdir()\nclass A:\n    def m(self, p):\n        p.touch()\n"
    assert _sites_in("new.py", source) == {"new.py::<module>", "new.py::A.m"}


class _Uses(_Scoped):
    def __init__(self):
        self.scope = []
        self.calls = {}
        self.named = {}

    def _site(self):
        return ".".join(self.scope) or "<module>"

    def visit_Call(self, node):
        func = node.func
        name = func.id if isinstance(func, ast.Name) else getattr(func, "attr", None)
        self.calls.setdefault(self._site(), set()).add(name)
        self.generic_visit(node)

    def visit_Name(self, node):
        if node.id in NAMED:
            self.named.setdefault(self._site(), set()).add(node.id)

    def visit_Attribute(self, node):
        if node.attr in NAMED:
            self.named.setdefault(self._site(), set()).add(node.attr)
        self.generic_visit(node)


def _uses():
    calls, named = {}, {}
    for path in sorted(CORE.rglob("*.py")):
        name = path.relative_to(CORE).as_posix()
        visitor = _Uses()
        visitor.visit(ast.parse(path.read_text(encoding="utf-8")))
        calls |= {f"{name}::{site}": found for site, found in visitor.calls.items()}
        named |= {f"{name}::{site}": found for site, found in visitor.named.items()}
    return calls, named


def test_every_caller_of_write_atomically_says_why_no_journal_names_its_file():
    calls, _ = _uses()
    found = {site for site, names in calls.items() if names & WHOLE}
    assert sorted(found - set(ATOMIC) - {"journal/_steps.py::write_draft_file"}) == []
    assert sorted(set(ATOMIC) - found) == []
    assert all(ATOMIC[site] != "unguarded" or site in UNGUARDED for site in ATOMIC)


def _in_place(call):
    func = call.func
    if isinstance(func, ast.Name):
        return func.id == "open" and "w" in str(_mode(call))
    if not isinstance(func, ast.Attribute) or _named(func, "os"):
        return False
    if _named(func, "shutil"):
        return func.attr in ("copy", "copy2", "copyfile")
    return func.attr in ("write_text", "write_bytes") or (
        func.attr == "open" and "w" in str(_mode(call))
    )


def _rebuilt(reached):
    return reached in MACHINE if isinstance(reached, str) else set(reached) <= GENERATES


def test_a_file_written_in_place_can_be_built_again_or_says_why_a_torn_one_loses_nothing():
    kept = {site for site in _census(_in_place) if not _rebuilt(REGISTER[site])}
    assert sorted(kept - set(IN_PLACE)) == [], "write a person's file with write_authored"
    assert sorted(set(IN_PLACE) - kept) == []


@pytest.mark.parametrize(
    "source, found",
    [
        ("def f(p):\n    p.write_text('x')\n", True),
        ("def f(p):\n    p.write_bytes(b'')\n", True),
        ("def f(p):\n    open(p, 'w')\n", True),
        ("def f(p):\n    p.open('wb')\n", True),
        ("def f(p, q):\n    shutil.copyfile(p, q)\n", True),
        ("def f(p):\n    p.open('a')\n    p.open('xb')\n", False),
        ("def f(p, q):\n    os.replace(p, q)\n    shutil.rmtree(p)\n", False),
        ("def f(p):\n    write_authored(p, 'x')\n", False),
    ],
)
def test_a_write_in_place_is_seen_and_an_append_or_a_whole_write_is_not(source, found):
    assert bool(_sites_in("new.py", source, _in_place)) == found


def test_every_guarded_writer_refuses_while_a_journal_names_its_file():
    calls, _ = _uses()
    found = {site for site, names in calls.items() if names & GUARDS}
    assert sorted(found - GUARDED - {"journal/_steps.py::write_draft_file"}) == []
    assert sorted(GUARDED - found) == []


def test_a_writer_naming_a_dossier_file_goes_through_the_guard():
    calls, named = _uses()
    writers = _census() | {site for site, names in calls.items() if names & WHOLE}
    unguarded = {site for site in writers & set(named) if site not in GUARDED}
    assert sorted(unguarded - set(UNGUARDED)) == []
    assert sorted(set(UNGUARDED) - unguarded) == []


def test_a_new_writer_of_a_dossier_file_is_seen_by_the_guard_census():
    visitor = _Uses()
    visitor.visit(ast.parse("def f(d):\n    write_atomically(d / SCOPE_MD, b'')\n"))
    assert "write_atomically" in visitor.calls["f"]
    assert visitor.named == {"f": {"SCOPE_MD"}}
    assert "new.py::f" not in GUARDED | set(UNGUARDED) | set(ATOMIC)
