"""Pure recommendation quality metrics (no Django/ML model imports)."""

from __future__ import annotations

import math
from itertools import combinations
from statistics import mean


def f1_score(precision: float, recall: float) -> float:
    if precision + recall == 0:
        return 0.0
    return 2 * (precision * recall) / (precision + recall)


def average_precision(relevant_items, recommended_items) -> float:
    hits = 0
    sum_precisions = 0.0
    relevant = set(relevant_items)
    for i, item in enumerate(recommended_items, start=1):
        if item in relevant:
            hits += 1
            sum_precisions += hits / i
    return 0.0 if hits == 0 else sum_precisions / hits


def dcg(relevant_items, recommended_items, k=None) -> float:
    relevant = set(relevant_items)
    dcg_value = 0.0
    for i, item in enumerate(recommended_items[:k], start=1):
        rel = 1 if item in relevant else 0
        dcg_value += (2 ** rel - 1) / math.log2(i + 1)
    return dcg_value


def idcg(relevant_items, k=None) -> float:
    ideal_rels = [1] * min(len(set(relevant_items)), k if k else len(set(relevant_items)))
    idcg_value = 0.0
    for i, rel in enumerate(ideal_rels, start=1):
        idcg_value += (2 ** rel - 1) / math.log2(i + 1)
    return idcg_value


def ndcg(relevant_items, recommended_items, k=None) -> float:
    denom = idcg(relevant_items, k)
    return 0.0 if denom == 0 else dcg(relevant_items, recommended_items, k) / denom


def reciprocal_rank(relevant_items, recommended_items) -> float:
    relevant = set(relevant_items)
    for i, item in enumerate(recommended_items, start=1):
        if item in relevant:
            return 1 / i
    return 0.0


def recall_at_k(recommended_books, relevant_books, k) -> float:
    relevant = set(relevant_books)
    if not relevant:
        return 0.0
    hits = len(set(list(recommended_books)[:k]).intersection(relevant))
    return hits / len(relevant)


def precision_at_k(recommended_books, relevant_books, k) -> float:
    if k == 0:
        return 0.0
    relevant = set(relevant_books)
    hits = len(set(list(recommended_books)[:k]).intersection(relevant))
    return hits / k


def coverage(all_recommended_items, all_items) -> float:
    all_items = set(all_items)
    if not all_items:
        return 0.0
    return len(set(all_recommended_items).intersection(all_items)) / len(all_items)


def novelty(recommended_items, item_popularity, total_users) -> float:
    if not recommended_items or total_users <= 0:
        return 0.0
    values = []
    for item in recommended_items:
        pop = max(int(item_popularity.get(item, 0)), 1)
        values.append(-math.log2(pop / total_users))
    return sum(values) / len(values)


def intra_list_diversity(recommended_items, distance_fn) -> float:
    items = list(recommended_items)
    if len(items) < 2:
        return 0.0
    distances = [distance_fn(a, b) for a, b in combinations(items, 2)]
    return sum(distances) / len(distances) if distances else 0.0


def summarize_metric_values(metric_values: dict[str, list[float]]) -> dict[str, float]:
    return {name: (mean(vals) if vals else 0.0) for name, vals in metric_values.items()}
