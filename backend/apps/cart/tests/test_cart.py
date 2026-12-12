import pytest
from rest_framework import status
from rest_framework.test import APIClient
from decimal import Decimal
from apps.categories.models import Category
from apps.products.models import Product
from apps.cart.models import Cart, CartItem


@pytest.mark.django_db
class TestCartAPI:
    def setup_method(self):
        self.client = APIClient()
        self.cat = Category.objects.create(name='Test', slug='test')
        self.product = Product.objects.create(
            category=self.cat, title='Item', slug='item',
            description='', price=Decimal('50.00'), stock=10
        )

    def test_get_cart_authenticated(self, user):
        self.client.force_authenticate(user=user)
        response = self.client.get('/api/cart/')
        assert response.status_code == status.HTTP_200_OK
        assert 'items' in response.data

    def test_cart_query_count_is_independent_of_item_count(self, user, django_assert_num_queries):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext

        self.client.force_authenticate(user=user)
        cart = Cart.objects.create(user=user)
        CartItem.objects.create(cart=cart, product=self.product, quantity=2)
        with CaptureQueriesContext(connection) as first:
            response = self.client.get('/api/cart/')
        assert response.data['subtotal'] == Decimal('100')
        product = Product.objects.create(title='Second', slug='second', price=10, stock=5)
        CartItem.objects.create(cart=cart, product=product, quantity=1)
        with django_assert_num_queries(len(first)):
            response = self.client.get('/api/cart/')
        assert response.data['total'] == Decimal('110')

    def test_add_to_cart(self, user):
        self.client.force_authenticate(user=user)
        response = self.client.post('/api/cart/add/', {
            'product': str(self.product.id),
            'quantity': 2
        }, format='json')
        assert response.status_code == status.HTTP_201_CREATED
        assert len(response.data['items']) == 1

    def test_add_to_cart_increases_quantity(self, user):
        self.client.force_authenticate(user=user)
        self.client.post('/api/cart/add/', {'product': str(self.product.id), 'quantity': 1}, format='json')
        response = self.client.post('/api/cart/add/', {'product': str(self.product.id), 'quantity': 3}, format='json')
        assert response.data['items'][0]['quantity'] == 4

    def test_last_item_can_be_added_once(self, user):
        self.product.stock = 1
        self.product.save(update_fields=['stock'])
        self.client.force_authenticate(user=user)
        data = {'product': str(self.product.id), 'quantity': 1}
        response = self.client.post('/api/cart/add/', data, format='json')
        assert response.status_code == 201
        assert response.data['items'][0]['quantity'] == 1
        assert self.client.post('/api/cart/add/', data, format='json').status_code == 400
        assert CartItem.objects.get(cart__user=user, product=self.product).quantity == 1

    def test_update_cart_item(self, user):
        self.client.force_authenticate(user=user)
        self.client.post('/api/cart/add/', {'product': str(self.product.id), 'quantity': 1}, format='json')
        cart = Cart.objects.get(user=user)
        item = cart.items.first()
        response = self.client.patch(
            f'/api/cart/items/{item.id}/',
            {'quantity': 5}, format='json'
        )
        assert response.status_code == status.HTTP_200_OK
        assert response.data['items'][0]['quantity'] == 5

    def test_remove_cart_item(self, user):
        self.client.force_authenticate(user=user)
        self.client.post('/api/cart/add/', {'product': str(self.product.id), 'quantity': 1}, format='json')
        cart = Cart.objects.get(user=user)
        item = cart.items.first()
        response = self.client.delete(f'/api/cart/items/{item.id}/')
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data['items']) == 0

    def test_cart_unauthenticated(self):
        response = self.client.get('/api/cart/')
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_merge_cart(self, user):
        self.client.force_authenticate(user=user)
        response = self.client.post('/api/cart/merge/', {
            'items': [
                {'product': str(self.product.id), 'quantity': 3}
            ]
        }, format='json')
        assert response.status_code == status.HTTP_200_OK
        assert response.data['items'][0]['quantity'] == 3

    def test_stock_and_partial_merge(self, user):
        import uuid
        self.client.force_authenticate(user=user)
        assert self.client.post('/api/cart/add/', {'product': str(self.product.id), 'quantity': 11}, format='json').status_code == 400
        response = self.client.post('/api/cart/merge/', {'items': [
            {'product': str(uuid.uuid4()), 'quantity': 1},
            {'product': 'not-a-uuid', 'quantity': 1},
            {'product': str(self.product.id), 'quantity': 2},
        ]}, format='json')
        assert response.status_code == 200
        assert len(response.data['skipped']) == 2
        assert response.data['items'][0]['quantity'] == 2
        item = CartItem.objects.get(cart__user=user, product=self.product)
        assert self.client.patch(f'/api/cart/items/{item.id}/', {'quantity': 11}, format='json').status_code == 400
        self.product.is_active = False; self.product.save()
        assert self.client.post('/api/cart/add/', {'product': str(self.product.id), 'quantity': 1}, format='json').status_code == 400
