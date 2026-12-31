"""Personalised PageRank over the topic graph, used when the hybrid rung places a phrase near
*several* topics. Both edge families feed the walk, an edge weighing its stronger reading.
"""

from chitragupta.core.corpus.topic_edges import WEIGHT_KEY

# Not a config knob: at a few dozen nodes the ranking is insensitive to it.
_DAMPING = 0.85
_ITERATIONS = 50


def _weights(graph: dict) -> dict:
    adjacency: dict = {topic["label"]: {} for topic in graph["topics"]}
    for family, key in WEIGHT_KEY.items():
        for edge in graph[f"edges_{family}"]:
            a, b, weight = edge["a"], edge["b"], edge[key]
            adjacency[a][b] = max(adjacency[a].get(b, 0.0), weight)
            adjacency[b][a] = max(adjacency[b].get(a, 0.0), weight)
    return adjacency


def personalised_pagerank(graph: dict, seeds: list) -> list:
    """Best first, scores summing to 1. A node with no edges hands its whole rank back to the seeds,
    so disconnected topics keep only what teleporting gives them.
    """
    adjacency = _weights(graph)
    nodes = sorted(adjacency)
    if not nodes:
        return []
    # dict.fromkeys: a duplicated seed would inflate the divisor and break the scores-sum-to-1
    # contract.
    seed_set = list(dict.fromkeys(seed for seed in seeds if seed in adjacency)) or nodes
    teleport = {node: (1.0 / len(seed_set) if node in seed_set else 0.0) for node in nodes}
    rank = dict(teleport)
    for _ in range(_ITERATIONS):
        incoming = {node: 0.0 for node in nodes}
        dangling = 0.0
        for node in nodes:
            total = sum(adjacency[node].values())
            if not total:
                dangling += rank[node]
                continue
            for other, weight in adjacency[node].items():
                incoming[other] += rank[node] * weight / total
        rank = {
            node: (1.0 - _DAMPING) * teleport[node]
            + _DAMPING * (incoming[node] + dangling * teleport[node])
            for node in nodes
        }
    return sorted(rank.items(), key=lambda pair: (-pair[1], pair[0]))
