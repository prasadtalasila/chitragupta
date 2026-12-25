"""How a line's Source cards print. A score is never printed for an unscored citation, and never
beside a passage it was not computed for.
"""

from chitragupta.core.progname import prog_for

CHECK = "Same words, different claim: read the passage before trusting this citation."


def _passage(card) -> list[str]:
    passage = card["passage"]
    if card["note"]:
        return [f"  source unavailable: {card['note']}"]
    if card["state"] == "unchecked":
        return ["  no passage until provenance runs"]
    if card["state"] == "edited":
        return ["  edited since the last check: no passage until provenance runs again"]
    if passage is None:
        return ["  no passage shares a distinctive word with this sentence"]
    if passage["digest"] is None:
        return [f"  p. {passage['page']}, a whole page: not quotable"]
    if passage["index"] is None:
        return ["  this passage is no longer in the paper: it was re-parsed since"]
    where = f"passage [{passage['index']}] of {passage['count']}"
    return [f"  p. {passage['page']} · {where}", f"  | {passage['text']}"]


def _entailment(card) -> str:
    support = card["support"]
    if support is None:
        return "support not run"
    if support["stale"]:
        return "support not run since this sentence changed"
    if support["score"] is None:
        return "not scored: no readable passage"
    score = f"{support['score']:.2f}"
    if not support["passage_known"]:
        return f"{score} · scored passage not recorded: re-run review support"
    other = support["passage"]
    if other is None:
        return score
    page = other["page"]
    return f"{score} · p. {page} -- the {score} is for a different passage, on p. {page}"


def _see(card) -> str:
    command = f"{prog_for('draft')} paper {card['citekey']}"
    passage = card["passage"]
    if passage is not None and passage["digest"] is None and passage["page"] is not None:
        return f"{command} --page {passage['page']}"
    if passage is None or passage["index"] is None:
        return command
    return f"{command} --passage {passage['digest'][:8]} --context 1"


def _wording(card) -> str:
    if card["state"] == "unchecked":
        return "not checked yet"
    return card["band"] or "not checked since this sentence changed"


def card_lines(card) -> list[str]:
    state = "not checked yet" if card["state"] == "unchecked" else card["state"]
    lines = [f"line {card['line']}: [@{card['citekey']}]  {state}", f"  > {card['claim']}"]
    lines += _passage(card)
    lines.append(f"  wording: {_wording(card)}")
    lines.append(f"  entailment: {_entailment(card)}")
    if card["state"] == "check":
        lines.append(f"  {CHECK}")
    lines.append(f"  see the source: {_see(card)}")
    return lines


def render(cards: list, line: int) -> str:
    if not cards:
        return f"no citation on line {line}\n"
    return "\n".join("\n".join(card_lines(card)) for card in cards) + "\n"
