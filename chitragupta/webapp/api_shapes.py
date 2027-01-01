"""Each answer a route sends that no `--json` prints, by the path of its generated schema under
`assets/schemas/`; the page validates each answer against it.
"""

from typing import Any

from chitragupta.core import results
from chitragupta.core.corpus.discover._graph import TopicGraph
from chitragupta.core.draft.carry.targets import CarryTargets
from chitragupta.core.draft.paper_passages import PaperPayload
from chitragupta.core.draft.style.live import LivePayload
from chitragupta.core.review.feedback import FeedbackPlaced
from chitragupta.webapp._jobs_events import CurrentJob
from chitragupta.webapp._routes._authored import AuthoredResult, ConfirmPayload
from chitragupta.webapp._routes.backup_upload import UploadedBackup
from chitragupta.webapp._routes.carry import Carried, CarryList, CarryUndone
from chitragupta.webapp._routes.dossier_file import DossierFile, DossierFiles, DossierSaved
from chitragupta.webapp._routes.draft_text import DraftSaved, DraftText
from chitragupta.webapp._routes.profile_cards import CardProblems, CardSaved
from chitragupta.webapp._routes.picks import Picked, PickTargetsAnswer
from chitragupta.webapp._routes.query import QueryCopied, QuerySent, QueryState
from chitragupta.webapp._routes.render_files import RenderedFiles, RenderedMarkdown
from chitragupta.webapp._routes.review_files import ReviewFiles, ReviewIndex
from chitragupta.webapp._routes.skeleton_keep import SkeletonKept
from chitragupta.webapp._status import StatusPayload
from chitragupta.webapp.agent import replies
from chitragupta.webapp.setup.app import SetupDoctor, SetupReview, SetupState

STATUS = "api/status"

SHAPES: dict[str, Any] = {
    STATUS: StatusPayload,
    "api/job": CurrentJob,
    "api/agent-prompt": replies.PromptAccepted,
    "api/agent-approval": replies.ApprovalAnswered,
    "api/agent-scope": replies.ScopeChosen,
    "api/agent-rollback": replies.RolledBack,
    "api/paper": PaperPayload,
    "api/refusal": results.RouteRefusal,
    "api/setup": SetupState,
    "api/setup-doctor": SetupDoctor,
    "api/setup-review": SetupReview,
    "api/confirm": ConfirmPayload,
    "api/pick-targets": PickTargetsAnswer,
    "api/picked": Picked,
    "api/carry-targets": CarryTargets,
    "api/carried": Carried,
    "api/carry-undone": CarryUndone,
    "api/carry-list": CarryList,
    "api/draft-text": DraftText,
    "api/draft-saved": DraftSaved,
    "api/draft-style-live": LivePayload,
    "api/feedback-placed": FeedbackPlaced,
    "api/dossier-file": DossierFile,
    "api/dossier-files": DossierFiles,
    "api/dossier-saved": DossierSaved,
    "api/review-files": ReviewFiles,
    "api/review-index": ReviewIndex,
    "api/rendered-files": RenderedFiles,
    "api/rendered-markdown": RenderedMarkdown,
    "api/topic-graph": TopicGraph,
    "api/agent-summary": replies.SummaryAsked,
    "api/agent-rewrite": replies.RewriteAsked,
    "api/agent-rewrite-state": replies.RewriteThreads,
    "api/query-state": QueryState,
    "api/query-copied": QueryCopied,
    "api/query-sent": QuerySent,
    "api/skeleton-kept": SkeletonKept,
    "api/uploaded-backup": UploadedBackup,
    "api/card-saved": CardSaved,
    "api/card-problems": CardProblems,
}

# A tier-4 answer holds its builder's payload, which its leaf's own schema checks.
LOOSE: dict[str, Any] = {"api/authored": AuthoredResult}
