import json

KEYS = ["verb", "command", "version", "refusal", "notes"]


def refusal_in(out, verb, reason, exit_code):
    document = json.loads(out)
    assert list(document) == KEYS
    assert document["verb"] == verb
    assert document["command"].endswith(" --json")
    assert (document["refusal"]["reason"], document["refusal"]["exit_code"]) == (reason, exit_code)
    return document
