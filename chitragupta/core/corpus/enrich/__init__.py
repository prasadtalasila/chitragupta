"""The enrichment layer, over the same corpus `corpus sync` maintains. The stdlib-only corpus and
drafting layers must not depend on it: its absence costs recall, never correctness. It extends the
*corpus* layer, which is why it takes the same write lock as sync.
"""
