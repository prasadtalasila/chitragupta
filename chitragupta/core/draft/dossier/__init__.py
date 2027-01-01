"""A draft's dossier: the package's names for the rest of the code. A module in the package takes
the shared names from `dossier_files`, never from here, which would be an import cycle.
"""

from chitragupta.core.draft.dossier_files import (
    DossierError,
    EVIDENCE_MD,
    FEEDBACK_JSON,
    FIGURE_CONVENTIONS_MD,
    FILES,
    GENRES,
    OUTLINE_MD,
    PAPER_MD,
    READER_JSON,
    REJECTED_MD,
    RETRIEVAL_MD,
    REVISIONS_MD,
    SCOPE_MD,
    SECTIONS_MD,
    STEERING_MD,
    STYLE_DISMISSED_MD,
    STYLE_FIXED_MD,
    STYLE_MD,
    _REVISION_MARKER_MODE,
    _SECTIONS_TEMPLATE,
    _corpus_rows,
    _resolve_dossier,
    all_dossiers,
    digest,
    dossier_dir,
    dossier_name,
    draft_name,
    draft_relpath,
    find_draft,
    known_citekeys,
)
from chitragupta.core.draft.scope_md import (
    recorded_corpus,
    recorded_genre,
    recorded_style,
    require_own_dossier,
)
from chitragupta.core.draft.dossier._argument import ArgumentFields, Objection, argument_fields
from chitragupta.core.draft.dossier.archive import export, restore
from chitragupta.core.draft.dossier._card import (
    DossierSetCardPayload,
    build_dossier_set_card,
    set_card,
)
from chitragupta.core.draft.dossier._citekeys import citekeys_by_section
from chitragupta.core.draft.dossier._glossary import glossary_terms
from chitragupta.core.draft.dossier._create import init
from chitragupta.core.draft.dossier._drift import drift, drift_all
from chitragupta.core.draft.dossier._language import set_language
from chitragupta.core.draft.dossier._list import (
    DossierEntry,
    DossierListPayload,
    build_dossier_list,
)
from chitragupta.core.draft.dossier._retrieval import log_retrieval
from chitragupta.core.draft.dossier._sections import sections, sections_markdown
from chitragupta.core.draft.dossier._versions import take
from chitragupta.core.draft.snapshots import Snapshot, VersionError, list_versions, resolve
