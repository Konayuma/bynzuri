from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from apps.categories.models import Category
from apps.products.models import Product


@pytest.fixture
def product(db):
    category = Category.objects.create(name='Hair Care', slug='hair-care')
    return Product.objects.create(category=category, title='Oil', slug='oil', description='x', price=Decimal('10.00'), stock=3)


@pytest.mark.django_db
@pytest.mark.parametrize('url', ['/api/products/', '/api/products/oil/', '/api/products/best-sellers/', '/api/products/new-arrivals/'])
def test_public_catalog_is_briefly_cacheable(product, url):
    response = APIClient().get(url)
    assert response.status_code == 200
    cache = response['Cache-Control']
    assert 'public' in cache and 'max-age=60' in cache
    assert 'Authorization' in response['Vary']


@pytest.mark.django_db
def test_categories_are_cacheable(product):
    assert 'max-age=300' in APIClient().get('/api/categories/')['Cache-Control']


@pytest.mark.django_db
def test_signed_in_catalog_request_is_private(product):
    user = get_user_model().objects.create_user(username='a@example.com', email='a@example.com', password='pass12345!')
    client = APIClient()
    client.force_authenticate(user)
    client.credentials(HTTP_AUTHORIZATION='Bearer token')
    response = client.get('/api/products/')
    assert response['Cache-Control'] == 'private, no-store'


@pytest.mark.django_db
def test_missing_product_is_not_cached(product):
    assert APIClient().get('/api/products/missing/')['Cache-Control'] == 'private, no-store'


@pytest.mark.django_db
def test_admin_product_list_is_private(product):
    admin = get_user_model().objects.create_superuser(username='s@example.com', email='s@example.com', password='pass12345!')
    client = APIClient()
    client.force_authenticate(admin)
    assert client.get('/api/products/manage/')['Cache-Control'] == 'private, no-store'


@pytest.mark.django_db
@pytest.mark.parametrize('url', ['/api/cart/', '/api/orders/', '/api/auth/profile/'])
def test_account_cart_and_order_responses_are_never_stored(url):
    user = get_user_model().objects.create_user(username='b@example.com', email='b@example.com', password='pass12345!')
    client = APIClient()
    client.force_authenticate(user)
    response = client.get(url)
    assert response['Cache-Control'] == 'private, no-store'
