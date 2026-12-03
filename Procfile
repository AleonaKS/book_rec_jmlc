release: python manage.py migrate --noinput && python manage.py collectstatic --noinput
web: gunicorn books_site.wsgi:application --bind 0.0.0.0:$PORT --workers ${WEB_CONCURRENCY:-2} --timeout ${GUNICORN_TIMEOUT:-120}
