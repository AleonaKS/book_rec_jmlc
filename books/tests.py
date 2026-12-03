from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APITestCase

from books.models import Book, BookRating, BookView, Genre, UserBookStatus, UserSearchQuery
from books.recommendations.metrics import (
    average_precision,
    coverage,
    f1_score,
    ndcg,
    novelty,
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
)

User = get_user_model()


class PureMetricsTests(TestCase):
    def test_ranking_metrics(self):
        relevant = {1, 3}
        recs = [1, 2, 3, 4]
        self.assertAlmostEqual(recall_at_k(recs, relevant, 4), 1.0)
        self.assertAlmostEqual(precision_at_k(recs, relevant, 4), 0.5)
        self.assertAlmostEqual(f1_score(0.5, 1.0), 2 * 0.5 * 1.0 / 1.5)
        self.assertGreater(average_precision(relevant, recs), 0.0)
        self.assertAlmostEqual(ndcg(relevant, [1, 3], 2), 1.0)
        self.assertAlmostEqual(reciprocal_rank(relevant, [2, 1, 3]), 0.5)

    def test_coverage_and_novelty(self):
        self.assertAlmostEqual(coverage([1, 2, 2], [1, 2, 3, 4]), 0.5)
        pop = {1: 100, 2: 10}
        self.assertGreater(novelty([2], pop, 100), novelty([1], pop, 100))


class BookModelTests(TestCase):
    def setUp(self):
        self.genre = Genre.objects.create(name="Sci-Fi")
        self.book = Book.objects.create(
            title="Dune",
            genre=self.genre,
            rating_chitai_gorod=9.5,
            description="Sci-fi classic",
            price=1000,
            image_link="https://example.com/dune.jpg",
        )
        self.user = User.objects.create_user(username="alice", password="password123")

    def test_book_str_and_rating(self):
        rating = BookRating.objects.create(user=self.user, book=self.book, rating=5)
        self.assertEqual(str(self.book), "Dune")
        self.assertEqual(rating.rating, 5)

    def test_user_book_status_unique(self):
        UserBookStatus.objects.create(user=self.user, book=self.book, status=UserBookStatus.STATUS_CART)
        obj = UserBookStatus.objects.get(user=self.user, book=self.book)
        obj.status = UserBookStatus.STATUS_WISHLIST
        obj.save()
        self.assertEqual(UserBookStatus.objects.filter(user=self.user, book=self.book).count(), 1)


class ApiSmokeTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="bob", password="password123")
        self.genre = Genre.objects.create(name="Fantasy")
        self.book = Book.objects.create(
            title="The Hobbit",
            genre=self.genre,
            new=True,
            description="Fantasy adventure",
            price=900,
            image_link="https://example.com/hobbit.jpg",
        )

    def test_record_book_view_anonymous(self):
        resp = self.client.post(reverse("record-book-view"), {"book_id": self.book.id, "duration_seconds": 12}, format="json")
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(BookView.objects.filter(book=self.book, user__isnull=True).exists())

    def test_book_rate_requires_auth_and_saves(self):
        url = reverse("book_rate", kwargs={"book_id": self.book.id})
        unauth = self.client.post(url, {"rating": 5}, format="json")
        self.assertEqual(unauth.status_code, 403)

        self.client.force_authenticate(user=self.user)
        auth = self.client.post(url, {"rating": 4}, format="json")
        self.assertEqual(auth.status_code, 200)
        self.assertEqual(BookRating.objects.get(user=self.user, book=self.book).rating, 4)

    def test_cart_and_bookmarks_endpoints(self):
        self.client.force_authenticate(user=self.user)
        add_cart = self.client.post(reverse("add_to_cart"), {"book_id": self.book.id}, format="json")
        self.assertEqual(add_cart.status_code, 200)
        self.assertTrue(UserBookStatus.objects.filter(user=self.user, book=self.book, status=UserBookStatus.STATUS_CART).exists())

        remove_cart = self.client.post(reverse("remove_from_cart"), {"book_id": self.book.id}, format="json")
        self.assertEqual(remove_cart.status_code, 200)
        self.assertFalse(UserBookStatus.objects.filter(user=self.user, book=self.book, status=UserBookStatus.STATUS_CART).exists())

        add_bm = self.client.post(reverse("add_to_bookmarks"), {"book_id": self.book.id}, format="json")
        self.assertEqual(add_bm.status_code, 200)
        self.assertTrue(UserBookStatus.objects.filter(user=self.user, book=self.book, status=UserBookStatus.STATUS_WISHLIST).exists())

    def test_search_history_endpoint(self):
        self.client.force_authenticate(user=self.user)
        resp = self.client.post(reverse("record_user_search"), {"query_text": "hobbit"}, format="json")
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(UserSearchQuery.objects.filter(user=self.user, query_text="hobbit").exists())

    def test_book_recommendations_endpoint_returns_trace_or_503(self):
        resp = self.client.get(reverse("book_recommendations", kwargs={"book_id": self.book.id}))
        self.assertIn(resp.status_code, [200, 503])
        self.assertIn("recommendations" if resp.status_code == 200 else "error", resp.json())


class OpenApiTests(APITestCase):
    def test_schema_endpoint_available(self):
        resp = self.client.get(reverse("schema"))
        self.assertEqual(resp.status_code, 200)
