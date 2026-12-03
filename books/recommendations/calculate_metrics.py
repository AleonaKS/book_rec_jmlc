import os
import sys

# Allow running this module as a standalone script from repo root.
if __name__ == "__main__" and not os.environ.get("DJANGO_SETTINGS_MODULE"):
    BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../.."))
    if BASE_DIR not in sys.path:
        sys.path.insert(0, BASE_DIR)
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "books_site.settings")
    import django

    django.setup()

import numpy as np
from collections import defaultdict
from books.models import Review, User, Book, BookVector

from .collaborative import get_similar_books_item_based, get_recommendations_for_user_user_based
from .content_based import get_similar_books_content, recommend_books_for_user_content, get_similar_books_combined
from .svd_model import get_svd_recommendations_for_user 
from .word2_vec import get_similar_books_by_w2v
from .node2vec_recommender import recommend_books_node2vec
from .torch_model import predict_torch
from .hybrid import hybrid_recommendations_for_user, hybrid_recommendations_for_book
from django.db import models
 

import csv
import math 
from statistics import mean
from itertools import combinations

# Метрики

from .metrics import (
    average_precision,
    coverage,
    dcg,
    f1_score,
    idcg,
    ndcg,
    novelty as novelty_metric,
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
)

# Coverage/diversity/novelty helpers


def distance(book1_id, book2_id):
    try:
        vec1 = np.array(BookVector.objects.get(book_id=book1_id).w2v_vector)
        vec2 = np.array(BookVector.objects.get(book_id=book2_id).w2v_vector)
    except BookVector.DoesNotExist:
        # If vectors are missing, assume max distance.
        return 1.0

    norm1 = np.linalg.norm(vec1)
    norm2 = np.linalg.norm(vec2)
    if norm1 == 0 or norm2 == 0:
        return 1.0

    cosine_sim = np.dot(vec1, vec2) / (norm1 * norm2)
    return 1 - cosine_sim


def diversity(recommended_items):
    if len(recommended_items) < 2:
        return 0.0
    distances = []
    for b1, b2 in combinations(recommended_items, 2):
        distances.append(distance(b1, b2))
    return sum(distances) / len(distances)
 

def get_recommendations_all_methods(user, TOP_N=10):
    recs = {}

    svd_books = get_svd_recommendations_for_user(user.id, top_n=TOP_N)
    svd_list = [b.id for b in svd_books]
    recs['svd'] = {'set': set(svd_list), 'list': svd_list}

    node2vec_df = recommend_books_node2vec(user.id, top_n=TOP_N)
    node2vec_list = node2vec_df['book_id'].tolist()
    recs['node2vec'] = {'set': set(node2vec_list), 'list': node2vec_list}

    all_book_ids = list(Book.objects.values_list('id', flat=True))
    preds = predict_torch(user.id, all_book_ids)
    sorted_preds = sorted(preds.items(), key=lambda x: x[1], reverse=True)[:TOP_N]
    torch_list = [bid for bid, score in sorted_preds]
    recs['torch'] = {'set': set(torch_list), 'list': torch_list}

    hybrid_books = hybrid_recommendations_for_user(user, top_n=TOP_N)
    hybrid_list = [b.id for b in hybrid_books]
    recs['hybrid'] = {'set': set(hybrid_list), 'list': hybrid_list}

    content_books = recommend_books_for_user_content(user, top_n=TOP_N)
    content_list = [b.id for b in content_books]
    recs['content'] = {'set': set(content_list), 'list': content_list}

    collab_books = get_recommendations_for_user_user_based(user.id, top_n=TOP_N)
    collab_list = [b.id for b in collab_books]
    recs['collaborative'] = {'set': set(collab_list), 'list': collab_list}

    read_books = get_read_books_for_user(user.id)
    if read_books:
        w2v_recs = get_similar_books_by_w2v(next(iter(read_books)), top_n=TOP_N)
        w2v_list = [rec['book'].id for rec in w2v_recs]
    else:
        w2v_list = []
    recs['word2vec'] = {'set': set(w2v_list), 'list': w2v_list}

    return recs



def get_relevant_books(user_id, rating_threshold=4):
    relevant = Review.objects.filter(user_id=user_id, rating__gte=rating_threshold).values_list('book_id', flat=True)
    return set(relevant)

# recall_at_k / precision_at_k imported from .metrics




def calculate_metrics_for_users_extended(
    TOP_N_list=None,
    year=2025,
    min_reads=2,
    rating_threshold=4,
    csv_path='metrics_results.csv',
    split_date=None,
):
    """Evaluate recommendation methods with ranking, coverage, diversity and novelty.

    time-based split:
    - if split_date is provided (YYYY-MM-DD), relevance uses reviews on/after split_date,
      while candidate users are selected by activity before split_date.
    - otherwise falls back to year-based filtering for backward compatibility.
    """
    if TOP_N_list is None:
        TOP_N_list = [10, 20, 30, 40]

    if split_date:
        from datetime import datetime

        split_dt = datetime.fromisoformat(str(split_date))
        candidate_reviews = Review.objects.filter(review_date__lt=split_dt)
        relevance_filter = {'review_date__gte': split_dt, 'rating__gte': rating_threshold}
    else:
        candidate_reviews = Review.objects.filter(review_date__year=year)
        relevance_filter = {'review_date__year': year, 'rating__gte': rating_threshold}

    users_ids = (
        candidate_reviews.values('user')
        .annotate(count=models.Count('book', distinct=True))
        .filter(count__gte=min_reads)
        .values_list('user', flat=True)
    )
    print(f"Найдено пользователей: {len(users_ids)} (year={year}, split_date={split_date})")

    all_books = set(Book.objects.values_list('id', flat=True))
    item_popularity = {
        row['book_id']: row['cnt']
        for row in Review.objects.values('book_id').annotate(cnt=models.Count('user', distinct=True))
    }
    total_users = max(User.objects.count(), 1)

    coverage_per_method_per_k = {k: defaultdict(set) for k in TOP_N_list}
    metrics = {k: defaultdict(lambda: defaultdict(list)) for k in TOP_N_list}

    for user_id in users_ids:
        user = User.objects.get(id=user_id)
        read_books = get_read_books_for_user(user_id, year=year, split_date=split_date)
        if not read_books:
            continue

        relevant = set(
            Review.objects.filter(user_id=user_id, **relevance_filter).values_list('book_id', flat=True)
        )
        if not relevant:
            continue

        recs_all = get_recommendations_all_methods(user, TOP_N=max(TOP_N_list))

        for k in TOP_N_list:
            for method, recs_dict in recs_all.items():
                rec_set = recs_dict['set']
                rec_list = recs_dict['list'][:k]

                coverage_per_method_per_k[k][method].update(rec_list)

                r = recall_at_k(rec_set, relevant, k)
                p = precision_at_k(rec_set, relevant, k)
                f1 = f1_score(p, r)
                ap = average_precision(relevant, rec_list)
                n = ndcg(relevant, rec_list, k)
                mrr = reciprocal_rank(relevant, rec_list)
                div = diversity(rec_list)
                nov = novelty_metric(rec_list, item_popularity, total_users)

                metrics[k][method]['recall'].append(r)
                metrics[k][method]['precision'].append(p)
                metrics[k][method]['f1'].append(f1)
                metrics[k][method]['map'].append(ap)
                metrics[k][method]['ndcg'].append(n)
                metrics[k][method]['mrr'].append(mrr)
                metrics[k][method]['diversity'].append(div)
                metrics[k][method]['novelty'].append(nov)

    summary = {}
    for k in TOP_N_list:
        summary[k] = {}
        for method in metrics[k]:
            summary[k][method] = {}
            for metric_name, vals in metrics[k][method].items():
                summary[k][method][metric_name] = mean(vals) if vals else 0.0
            summary[k][method]['coverage'] = coverage(coverage_per_method_per_k[k][method], all_books)

    with open(csv_path, mode='w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        header = ['TOP_N', 'Method', 'Recall', 'Precision', 'F1', 'MAP', 'NDCG', 'MRR', 'Coverage', 'Diversity', 'Novelty']
        writer.writerow(header)
        for k in TOP_N_list:
            for method, met_dict in summary[k].items():
                writer.writerow([
                    k,
                    method,
                    f"{met_dict.get('recall', 0):.4f}",
                    f"{met_dict.get('precision', 0):.4f}",
                    f"{met_dict.get('f1', 0):.4f}",
                    f"{met_dict.get('map', 0):.4f}",
                    f"{met_dict.get('ndcg', 0):.4f}",
                    f"{met_dict.get('mrr', 0):.4f}",
                    f"{met_dict.get('coverage', 0):.4f}",
                    f"{met_dict.get('diversity', 0):.4f}",
                    f"{met_dict.get('novelty', 0):.4f}",
                ])

    print(f"Метрики посчитаны и сохранены в {csv_path}")
    return summary

def get_read_books_for_user(user_id, year=2025, split_date=None):
    qs = Review.objects.filter(user_id=user_id)
    if split_date:
        from datetime import datetime

        split_dt = datetime.fromisoformat(str(split_date))
        qs = qs.filter(review_date__lt=split_dt)
    elif year is not None:
        qs = qs.filter(review_date__year=year)
    return set(qs.values_list('book_id', flat=True).distinct())




# ===== from books.models import User, Review, Book
# from recommendations.svd_model import get_svd_recommendations_for_user
# from recommendations.torch_model import recommend_books_for_user_simple
# from recommendations.node2vec_recommender import recommend_books_node2vec
# from recommendations.calculate_metrics import (
#     recall_at_k, precision_at_k, f1_score, average_precision, ndcg, reciprocal_rank, diversity
# )

# def get_relevant_books(user_id, rating_threshold=4):
#     relevant = Review.objects.filter(user_id=user_id, rating__gte=rating_threshold).values_list('book_id', flat=True)
#     return set(relevant)

# def calculate_metrics_for_model(model_name, user_ids, top_n=10, rating_threshold=4):
#     metrics_accum = {
#         'recall': [],
#         'precision': [],
#         'f1': [],
#         'map': [],
#         'ndcg': [],
#         'mrr': [],
#         'diversity': []
#     }

#     for user_id in user_ids:
#         user = User.objects.get(id=user_id)
#         relevant = get_relevant_books(user_id, rating_threshold)
#         if not relevant:
#             continue

#         # Получаем рекомендации по модели
#         if model_name == 'svd':
#             rec_books = get_svd_recommendations_for_user(user.id, top_n=top_n)
#             rec_list = [b.id for b in rec_books]
#         elif model_name == 'torch':
#             rec_books = recommend_books_for_user_simple(user.id, top_n=top_n)
#             rec_list = [b.id for b in rec_books]
#         elif model_name == 'node2vec':
#             df = recommend_books_node2vec(user.id, top_n=top_n)
#             rec_list = df['book_id'].tolist()
#         else:
#             raise ValueError(f"Unknown model name: {model_name}")

#         rec_set = set(rec_list)

#         r = recall_at_k(rec_set, relevant, top_n)
#         p = precision_at_k(rec_set, relevant, top_n)
#         f1 = f1_score(p, r)
#         ap = average_precision(relevant, rec_list)
#         n = ndcg(relevant, rec_list, top_n)
#         mrr = reciprocal_rank(relevant, rec_list)
#         div = diversity(rec_list)

#         metrics_accum['recall'].append(r)
#         metrics_accum['precision'].append(p)
#         metrics_accum['f1'].append(f1)
#         metrics_accum['map'].append(ap)
#         metrics_accum['ndcg'].append(n)
#         metrics_accum['mrr'].append(mrr)
#         metrics_accum['diversity'].append(div)

#     # Средние по всем пользователям
#     from statistics import mean
#     summary = {metric: mean(vals) if vals else 0.0 for metric, vals in metrics_accum.items()}
#     return summary

# # Пример вызова
# if __name__ == '__main__':
#     # Получаем пользователей с минимум 2 прочитанными книгами за 2025 год
#     users_ids = (
#         Review.objects.filter(review_date__year=2025)
#         .values('user')
#         .annotate(count=models.Count('book', distinct=True))
#         .filter(count__gte=2)
#         .values_list('user', flat=True)
#     )

#     top_n = 10
#     for model in ['svd', 'torch', 'node2vec']:
#         print(f"Метрики для модели {model}:")
#         summary = calculate_metrics_for_model(model, users_ids, top_n=top_n)
#         for metric, val in summary.items():
#             print(f"  {metric}: {val:.4f}")
#         print()
