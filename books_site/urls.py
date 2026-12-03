"""
URL configuration for books_site project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/4.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path
from django.contrib.auth import views as auth_views
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView
from books import views
from books.api_views import (
    autocomplete_books, book_rate, record_book_view,
    record_user_search, get_user_search_history,
    add_to_cart, remove_from_cart, add_to_bookmarks, remove_from_bookmarks,
    subscribe_author, unsubscribe_author, subscribe_cycle, unsubscribe_cycle,
    book_recommendations,
) 
   

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', views.home_view, name='home'),
    path('registration/', views.registration, name='registration'),
    path('login/', auth_views.LoginView.as_view(), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('autocomplete/', autocomplete_books, name='autocomplete_books'),
    path('profile/', views.profile, name='profile'),
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
    path('api/redoc/', SpectacularRedocView.as_view(url_name='schema'), name='redoc'),
    path('api/record-book-view/', record_book_view, name='record-book-view'),
    path('api/record_user_search/', record_user_search, name='record_user_search'),
    path('api/get_user_search_history/', get_user_search_history, name='get_user_search_history'),
    path('search/', views.search_books, name='search_books'),
    path('cart/', views.cart, name='cart'),
    path('bookmarks/', views.bookmarks, name='bookmarks'),
    path('books/<int:book_id>/', views.book_detail, name='book_detail'),
    path('books/<int:book_id>/rate/', book_rate, name='book_rate'),
    path('api/books/<int:book_id>/recommendations/', book_recommendations, name='book_recommendations'),
    path('api/cart/add/', add_to_cart, name='add_to_cart'),
    path('api/cart/remove/', remove_from_cart, name='remove_from_cart'),
    path('api/bookmarks/add/', add_to_bookmarks, name='add_to_bookmarks'),
    path('api/bookmarks/remove/', remove_from_bookmarks, name='remove_from_bookmarks'),

    path('books/user/<int:user_id>/', views.books_by_user, name='books_by_user'),
    path('books/', views.books_by_category, name='books_by_category'),
    path('books/<category_slug>/', views.books_by_category, name='books_by_category'),
    path('catalog/', views.catalog, name='catalog'),

    path('subscribe/author/<int:author_id>/', subscribe_author, name='subscribe_author'),
    path('unsubscribe/author/<int:author_id>/', unsubscribe_author, name='unsubscribe_author'),
    path('subscribe/cycle/<int:cycle_id>/', subscribe_cycle, name='subscribe_cycle'),
    path('unsubscribe/cycle/<int:cycle_id>/', unsubscribe_cycle, name='unsubscribe_cycle'),
]

 
 