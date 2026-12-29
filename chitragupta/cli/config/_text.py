"""What `set` and `wizard` print."""

from chitragupta.core.settings import checks
from chitragupta.core.settings.commands import ConfigSavePayload


def review_text(review: checks.Review) -> str:
    lines = [f"{c.name}: {c.old or 'unset'} -> {c.new or 'unset'}" for c in review.changes]
    return "\n".join([*lines, *(f"warning: {warning}" for warning in review.warnings)])


def saved_text(payload: ConfigSavePayload) -> str:
    if not payload["changes"]:
        return "Nothing changed.\n"
    if not payload["saved"]:
        return "Nothing was written.\n"
    warned = "".join(f"warning: {warning}\n" for warning in payload["warnings"])
    return f"{warned}Saved config.toml.\n"
