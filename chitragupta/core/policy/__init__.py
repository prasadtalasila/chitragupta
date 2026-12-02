"""The approval model's policy: the tier table as data and `decide`.

A hook imports it on every tool call, so it imports nothing here and its
modules import only the standard library and `core/refusals.py`."""
