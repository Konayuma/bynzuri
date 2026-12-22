from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APIClient

from apps.categories.models import Category
from apps.delivery.models import DeliveryMethod
from apps.orders.models import Order, OrderItem
from apps.orders.services import transition_order
from apps.products.models import Product, SaleCampaign, StoreDiscount
from apps.reviews.models import Review
from config.catalog_cache import invalidate_catalog_cache

pytestmark = pytest.mark.django_db


@pytest.fixture
def product():
    category = Category.objects.create(name='Hair Care', slug='hair-care')
    return Product.objects.create(category=category, title='Oil', slug='oil', description='x', price=Decimal('10.00'), stock=3)


def queries_for(url, client=None):
    with CaptureQueriesContext(connection) as queries:
        response = (client or APIClient()).get(url)
    assert response.status_code == 200
    return len(queries), response


@pytest.mark.parametrize('url', [
    '/api/products/', '/api/products/oil/', '/api/products/best-sellers/', '/api/products/new-arrivals/',
    '/api/products/campaign/', '/api/categories/', '/api/delivery/methods/', '/api/delivery/provinces/',
])
def test_repeat_public_reads_skip_the_database(product, url):
    count, first = queries_for(url)
    assert count > 0
    count, second = queries_for(url)
    assert count == 0
    assert second.content == first.content
    assert second.get('Cache-Control') == first.get('Cache-Control')


def test_different_filters_are_cached_separately(product):
    assert queries_for('/api/products/?search=oil')[1].data['count'] == 1
    assert queries_for('/api/products/?search=soap')[1].data['count'] == 0


def test_changes_are_visible_immediately(product):
    client = APIClient()
    url = '/api/products/oil/'
    client.get(url)

    product.price = Decimal('20.00')
    product.save()
    assert client.get(url).data['price'] == '20.00'

    StoreDiscount.objects.create(pk=1, percent=Decimal('50'))
    assert client.get(url).data['sale_price'] == Decimal('10.00')

    today = timezone.localdate()
    client.get('/api/products/campaign/')
    SaleCampaign.objects.update_or_create(pk=1, defaults={
        'title': 'Sale', 'percent': 60, 'starts_on': today, 'ends_on': today + timedelta(days=1), 'enabled': True, 'show_banner': True})
    assert client.get('/api/products/campaign/').data['title'] == 'Sale'

    user = get_user_model().objects.create_user(username='r@example.com', email='r@example.com', password='pass12345!')
    Review.objects.create(product=product, user=user, rating=5, comment='Good', is_approved=True)
    assert client.get(url).data['review_count'] == 1

    product.delete()
    assert client.get(url).status_code == 404


def test_cancelled_order_stock_is_visible_immediately(product):
    order = Order.objects.create(status='awaiting_payment', province='Lusaka', town='Lusaka', street_address='1',
                                 phone='0971111111', delivery_method='x', payment_method='mtn_momo')
    OrderItem.objects.create(order=order, product=product, product_title='Oil', quantity=2, price_at_purchase=10)
    client = APIClient()
    assert client.get('/api/products/oil/').data['stock'] == 3
    transition_order(order.pk, 'cancelled')
    assert client.get('/api/products/oil/').data['stock'] == 5


def test_hidden_products_stay_out_of_the_public_cache(product):
    Product.objects.create(title='Draft', slug='draft', description='x', price=1, is_active=False)
    admin = get_user_model().objects.create_superuser(username='s@example.com', email='s@example.com', password='pass12345!')
    client = APIClient()
    client.force_authenticate(admin)
    assert queries_for('/api/products/manage/', client)[1].data['count'] == 2
    assert queries_for('/api/products/manage/', client)[0] > 0
    assert queries_for('/api/products/')[1].data['count'] == 1
    assert APIClient().get('/api/products/manage/').status_code == 401


def test_delivery_method_changes_are_visible_immediately():
    invalidate_catalog_cache()
    client = APIClient()
    assert client.get('/api/delivery/methods/').data == []
    DeliveryMethod.objects.create(name='Courier', price=Decimal('35.00'), estimated_days='1')
    assert len(client.get('/api/delivery/methods/').data) == 1


@pytest.mark.django_db(transaction=True)
def test_cache_is_dropped_again_on_commit(product):
    from django.db import transaction
    client = APIClient()
    with transaction.atomic():
        Product.objects.filter(pk=product.pk).update(stock=9)
        invalidate_catalog_cache()
        version = _version()
    assert _version() != version
    assert client.get('/api/products/oil/').data['stock'] == 9


def _version():
    from django.core.cache import caches
    return caches['catalog'].get('version')
