"""Which files of `content/` belong to the drafts that `dossier export` names."""

from pathlib import PurePosixPath

from chitragupta.core import review


def matches(relative: PurePosixPath, names: list[str]) -> bool:
    if not names:
        return True
    text = relative.as_posix()
    stem = relative.with_suffix("").as_posix()
    return any(text == name or stem == name or text.startswith(f"{name}/") for name in names)


def _strip_aid_suffix(relative: PurePosixPath) -> PurePosixPath:
    """`survey.provenance.md` -> `survey`. Only if the suffix is in `review.AIDS`, so a draft named
    `survey.v2.md` keeps its `.v2`.
    """
    stem = relative.with_suffix("")
    if stem.suffix.lstrip(".") in review.AIDS:
        return stem.with_suffix("")
    return stem


def _strip_sidecar_suffix(relative: PurePosixPath) -> PurePosixPath:
    """`survey.evidence.pdf` -> `survey`. Exactly `.evidence`, for the reason `_strip_aid_suffix`
    gives.
    """
    # Deferred: `core/draft/evidence_appendix.py` imports this package. Spelling "evidence"
    # here instead would let the writer, this matcher and .gitignore drift.
    from chitragupta.core.draft import evidence_appendix

    stem = relative.with_suffix("")
    if stem.suffix.lstrip(".") == evidence_appendix.SUFFIX:
        return stem.with_suffix("")
    return relative


def match_target(label: str, relative: PurePosixPath) -> PurePosixPath:
    """A dossier is one directory deeper than its draft, so match its parent. Reports and the
    evidence sidecar carry an extra suffix, so strip exactly that one, not "two suffixes", which
    breaks `survey.v2.md`.
    """
    if label == "dossiers":
        return relative.parent
    if label == "review":
        return _strip_aid_suffix(relative)
    if label == "rendered":
        return _strip_sidecar_suffix(relative)
    return relative
