# Book Recommendation System (`books_site`)

Full-stack Django book recommendation platform with catalog/search flows, user behavior tracking, multiple recommendation algorithms, evaluation utilities, and Render deployment.

> Portfolio project: demonstrates backend engineering, recommendation pipelines, and ML evaluation workflow in one codebase.

## Key Features

- **Catalog & user flows:** book catalog/detail/search, ratings, cart/bookmarks, subscriptions, profile preferences.
- **Behavior tracking:** book views (duration/scroll), search queries, ratings/reviews.
- **Recommendation stack:**
  - behavioral/ranking recommendations (popular/new/soon, recency decay, search/view signals),
  - collaborative filtering (user-based/item-based),
  - content-based (metadata + TF-IDF review vectors),
  - matrix factorization (Surprise SVD),
  - neural embedding model (PyTorch),
  - Word2Vec / Node2Vec recommenders,
  - hybrid weighted fusion.
- **Evaluation:** ranking/quality metrics including Recall@K, Precision@K, F1, MAP, NDCG, MRR, Coverage, Diversity, Novelty; supports year-based and time-split evaluation.
- **API & docs:** DRF endpoints + OpenAPI schema/Swagger/Redoc.
- **Deployment:** Docker, Gunicorn + WhiteNoise, Render config, GitHub Actions deploy hook.

## Tech Stack

- **Backend:** Django 4.2, Django REST Framework, django-filter
- **Search:** django-haystack + Whoosh
- **Data/ML:** pandas, numpy, scikit-learn, scikit-surprise, torch, gensim, node2vec
- **Scraping:** Scrapy
- **Infra:** Docker, Gunicorn, WhiteNoise, Render, GitHub Actions

## Project Structure

```text
books_site/
  books/                  # main app: models, views, api, templates, recommendations
    recommendations/      # CF/content/SVD/torch/w2v/node2vec/hybrid/metrics
    management/commands/  # parsing, generate_recommendations, calculate_metrics
  books_site/             # Django settings/urls/wsgi/asgi
  scraper/                # Scrapy project
  Dockerfile
  Procfile
  render.yaml
  requirements.txt
  .env.example
```

## Quickstart (Local)

### 1. Setup

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
```

Set at least:

```env
SECRET_KEY=your-local-secret
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1
CSRF_TRUSTED_ORIGINS=http://localhost:8000,http://127.0.0.1:8000
```

### 2. Initialize DB

```bash
python manage.py migrate
python manage.py createsuperuser  # optional
python manage.py collectstatic --noinput
```

### 3. Run

```bash
python manage.py runserver
```

App: `http://127.0.0.1:8000/`

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `SECRET_KEY` | insecure dev fallback | Django secret key (set in production) |
| `DEBUG` | `False` | Debug mode |
| `ALLOWED_HOSTS` | localhost,127.0.0.1,.onrender.com | Comma-separated hosts |
| `CSRF_TRUSTED_ORIGINS` | Render defaults | Comma-separated trusted origins |
| `DATABASE_URL` | SQLite | Optional DB URL (Postgres recommended in prod) |
| `DB_SSL_REQUIRE` | `not DEBUG` | Require SSL for DB URL config |
| `SECURE_SSL_REDIRECT` | `True` in prod | HTTPS redirect |
| `LOG_LEVEL` | `INFO` | Logging level |
| `CACHE_BACKEND` | locmem | Django cache backend |
| `CACHE_TIMEOUT` | `300` | Cache TTL seconds |

See `.env.example` for full list.

## Data / Recommendation Pipeline

From repo root (`manage.py` location):

```bash
# 1) Scrape/import data (if using scraper pipeline)
python manage.py parsing
# or manually:
python import_books.py
python import_reviews.py

# 2) Build search index
python manage.py rebuild_index

# 3) Generate recommendation artifacts/models
python manage.py generate_recommendations

# 4) Evaluate recommendation quality
python manage.py calculate_metrics
```

Generated artifacts may include model/vector files (`*.pkl`, `*.pth`, embeddings). In production, version and store them externally/object storage for reproducibility.

## Recommendation Evaluation

Metrics implemented in `books/recommendations/metrics.py` and evaluation workflow in `books/recommendations/calculate_metrics.py`:

- **Ranking:** Recall@K, Precision@K, F1@K, MAP, NDCG, MRR
- **Beyond accuracy:** Coverage, Diversity, Novelty
- **Splits:** year-based (legacy) and `split_date` time-based evaluation

Example (Python/Django shell):

```python
from books.recommendations.calculate_metrics import calculate_metrics_for_users_extended
summary = calculate_metrics_for_users_extended(
    TOP_N_list=[10, 20],
    split_date="2025-01-01",
    csv_path="metrics_results.csv",
)
```

## API Documentation

OpenAPI/Swagger endpoints (drf-spectacular):

- Schema: `GET /api/schema/`
- Swagger UI: `GET /api/docs/`
- Redoc: `GET /api/redoc/`

Useful API endpoints:

- `POST /api/record-book-view/` — record view/scroll/duration
- `POST /books/<id>/rate/` — rate a book (auth)
- `POST /api/cart/add/`, `POST /api/cart/remove/`
- `POST /api/bookmarks/add/`, `POST /api/bookmarks/remove/`
- `GET /api/books/<id>/recommendations/` — similar books with explanation trace (`reason_codes`)

## Production Deployment (Render)

This repo includes:

- `Dockerfile` (Gunicorn + entrypoint with migrate/collectstatic)
- `Procfile` (release + web)
- `render.yaml` (Render blueprint)
- `.github/workflows/deploy.yml` (Render deploy hook trigger)

### Render setup

1. Create a Render Web Service from this repo.
2. Set env vars (`SECRET_KEY`, `DEBUG=False`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `DATABASE_URL` for Postgres).
3. Build command:
   ```bash
   pip install -r requirements.txt && python manage.py collectstatic --noinput
   ```
4. Start command:
   ```bash
   python manage.py migrate --noinput && gunicorn books_site.wsgi:application --bind 0.0.0.0:$PORT --workers ${WEB_CONCURRENCY:-2} --timeout ${GUNICORN_TIMEOUT:-120}
   ```

For GitHub Actions deploy hook, add `RENDER_DEPLOY_HOOK` repository secret.

## Testing

```bash
python manage.py test
```

Current tests cover pure recommendation metrics, model smoke behavior, core API endpoints, and OpenAPI schema availability.

## Security Notes

- Do not commit `.env` or secrets.
- Keep `DEBUG=False` in production.
- Restrict `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS`.
- Use strong `SECRET_KEY` and Postgres in production.
- Review dependency updates regularly, especially ML packages.

## Roadmap / Improvements

- Precompute and cache recommendation lists per user/book with invalidation.
- Add asynchronous model training/recomputation jobs (Celery/RQ).
- Expand test coverage for recommendation pipelines and data imports.
- Add experiment tracking/model artifact versioning.
- Add observability dashboard for recommendation CTR/conversion/latency.
