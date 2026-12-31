"""The topic graph's two edge families, as `topic_graph.json` stores them."""

from typing import TypedDict


class OverlapEdge(TypedDict):
    a: str
    b: str
    jaccard: float
    overlap_coeff: float
    p_value: float
    shared: list[str]


class SemanticEdge(TypedDict):
    a: str
    b: str
    similarity: float
    bridge: list[str]


# The field that says how strong an edge is. `topic_graph.json` also stores these names.
WEIGHT_KEY = {"overlap": "overlap_coeff", "semantic": "similarity"}
