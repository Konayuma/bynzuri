from datetime import timedelta
from decimal import Decimal
import json

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.analytics.ml import (
    kmeans_plusplus,
    rank_products_bandit,
    train_all_models,
)
from apps.analytics.models import (
    CustomerSegment,
    ProductBanditStat,
    ProductSimilarity,
    PropensityModelState,
    UserEvent,
)
from apps.categories.models import Category
from apps.orders.models import Order, OrderItem
from apps.products.models import Product

User = get_user_model()


@pytest.mark.django_db
class TestAnalyticsAndLightweightML:
    def setup_method(self):
        self.client = APIClient()
        self.admin = User.objects.create_superuser(
            username='ml_admin', email='ml_admin@test.com', password='testpass123'
        )
        self.cat_hair = Category.objects.create(name='Hair Oils', slug='hair-oils')
        self.cat_skin = Category.objects.create(name='Skin Care', slug='skin-care')

        self.p1 = Product.objects.create(
            category=self.cat_hair,
            title='Growth Elixir',
            slug='growth-elixir',
            description='Botanical elixir',
            price=Decimal('180.00'),
            stock=15,
        )
        self.p2 = Product.objects.create(
            category=self.cat_hair,
            title='Chebe Butter',
            slug='chebe-butter',
            description='Moisturizing butter',
            price=Decimal('220.00'),
            stock=12,
        )
        self.p3 = Product.objects.create(
            category=self.cat_skin,
            title='Raw Shea Whip',
            slug='raw-shea-whip',
            description='Organic body butter',
            price=Decimal('150.00'),
            stock=10,
        )

    def _create_paid_order(self, user, amount: str, product: Product, days_ago: int = 0):
        order = Order.objects.create(
            user=user,
            total_amount=Decimal(amount),
            delivery_fee=Decimal('0.00'),
            grand_total=Decimal(amount),
            province='Lusaka',
            town='Lusaka',
            street_address='10 Cairo Rd',
            phone='260977000111',
            delivery_method='courier',
            payment_method='mtn_momo',
            status='paid',
        )
        if days_ago:
            past = timezone.now() - timedelta(days=days_ago)
            Order.objects.filter(pk=order.pk).update(created_at=past)
        OrderItem.objects.create(
            order=order,
            product=product,
            product_title=product.title,
            quantity=1,
            price_at_purchase=Decimal(amount),
        )
        return order

    def test_event_ingestion_batch_and_sendbeacon_plaintext(self):
        res = self.client.post(
            '/api/analytics/events/',
            {
                'session_id': 'sess_alpha_1',
                'events': [
                    {'event_type': 'product_click', 'product_id': str(self.p1.id)},
                    {'event_type': 'product_view', 'product_slug': self.p1.slug},
                    {'event_type': 'add_to_cart', 'product_id': str(self.p1.id), 'metadata': {'qty': 1}},
                    {'event_type': 'search', 'metadata': {'query': 'growth oil', 'huge': 'x' * 300}},
                ],
            },
            format='json',
        )
        assert res.status_code == status.HTTP_202_ACCEPTED
        assert res.data['recorded'] == 4

        # Counters are rebuilt from the event log by the training job, not on every request.
        assert not ProductBanditStat.objects.exists()
        train_all_models()
        stat = ProductBanditStat.objects.get(product=self.p1)
        assert stat.clicks == 1
        assert stat.views == 1
        assert stat.cart_adds == 1

        search_evt = UserEvent.objects.get(event_type='search')
        assert search_evt.metadata['query'] == 'growth oil'
        assert len(search_evt.metadata['huge']) == 120

        # Verify navigator.sendBeacon text/plain payload support
        beacon_payload = json.dumps({
            'session_id': 'sess_beacon',
            'event_type': 'product_click',
            'product_slug': self.p2.slug,
        })
        res_beacon = self.client.post(
            '/api/analytics/events/',
            data=beacon_payload,
            content_type='text/plain',
        )
        assert res_beacon.status_code == status.HTTP_202_ACCEPTED
        train_all_models()
        assert ProductBanditStat.objects.get(product=self.p2).clicks == 1

    def test_kmeans_plusplus_and_rfm_customer_segmentation(self):
        pts = [[0.0, 0.0], [0.1, 0.1], [10.0, 10.0], [10.2, 9.9]]
        labels, centroids = kmeans_plusplus(pts, k=2, seed=42)
        assert len(centroids) == 2
        assert labels[0] == labels[1]
        assert labels[2] == labels[3]
        assert labels[0] != labels[2]

        vip = User.objects.create_user(username='vip', email='vip@test.com', password='pw', role='customer')
        lapsed = User.objects.create_user(username='lapsed', email='lapsed@test.com', password='pw', role='customer')
        new_b = User.objects.create_user(username='newb', email='newb@test.com', password='pw', role='customer')
        browser = User.objects.create_user(username='browser', email='browser@test.com', password='pw', role='customer')

        for _ in range(5):
            self._create_paid_order(vip, '450.00', self.p1, days_ago=2)
        self._create_paid_order(lapsed, '120.00', self.p3, days_ago=120)
        self._create_paid_order(new_b, '150.00', self.p2, days_ago=3)

        for _ in range(6):
            UserEvent.objects.create(
                session_id='sess_browser',
                user=browser,
                event_type='product_view',
                product=self.p1,
            )

        summary = train_all_models()
        assert summary['segments']['segmented_users'] == 4

        assert CustomerSegment.objects.get(user=vip).segment == 'vip'
        assert CustomerSegment.objects.get(user=browser).segment == 'window_shopper'
        assert CustomerSegment.objects.get(user=lapsed).segment == 'at_risk'

    def test_item_similarity_and_recommendations_api(self):
        # Co-engagement between p1 and p2 across multiple shoppers
        for idx in range(5):
            sid = f'co_shopper_{idx}'
            UserEvent.objects.create(session_id=sid, event_type='product_view', product=self.p1)
            UserEvent.objects.create(session_id=sid, event_type='add_to_cart', product=self.p1)
            UserEvent.objects.create(session_id=sid, event_type='add_to_cart', product=self.p2)

        train_all_models()
        sim_p2 = ProductSimilarity.objects.get(source=self.p1, target=self.p2)
        assert sim_p2.score > 0.8

        # Item-to-item endpoint returns p2 first for p1
        res_item = self.client.get('/api/analytics/recommendations/', {'product': self.p1.slug, 'limit': 2})
        assert res_item.status_code == status.HTTP_200_OK
        assert res_item.data['results'][0]['slug'] == self.p2.slug

        # Session-based personalized endpoint recommends p2 when a new visitor views p1
        UserEvent.objects.create(session_id='live_visitor', event_type='product_view', product=self.p1)
        res_sess = self.client.get('/api/analytics/recommendations/', {'session_id': 'live_visitor', 'limit': 2})
        assert res_sess.status_code == status.HTTP_200_OK
        assert res_sess.data['results'][0]['slug'] == self.p2.slug
        compact = self.client.get('/api/analytics/recommendations/', {
            'session_id': 'live_visitor', 'limit': 2, 'known': str(self.p2.pk),
        }).data
        assert compact['ids'][0] == str(self.p2.pk)
        assert [row['id'] for row in compact['results']] == [
            pk for pk in compact['ids'] if pk != str(self.p2.pk)
        ]

    def test_thompson_sampling_bandit_ranking_prioritizes_proven_in_stock_items(self):
        ProductBanditStat.objects.create(
            product=self.p1, impressions=80, clicks=5, views=5, cart_adds=0, purchases=0
        )
        ProductBanditStat.objects.create(
            product=self.p2, impressions=80, clicks=35, views=30, cart_adds=20, purchases=12
        )
        out_of_stock = Product.objects.create(
            category=self.cat_skin,
            title='Sold Out Balm',
            slug='sold-out-balm',
            description='Out',
            price=Decimal('99.00'),
            stock=0,
        )
        ProductBanditStat.objects.create(
            product=out_of_stock, impressions=50, clicks=40, views=40, cart_adds=30, purchases=20
        )

        ranked = rank_products_bandit([self.p1, self.p2, out_of_stock], deterministic=True)
        assert ranked[0].id == self.p2.id
        assert ranked[-1].id == out_of_stock.id

    def test_sgd_logistic_regression_propensity_and_session_insight(self):
        # Create 8 converting sessions and 8 non-converting bounce sessions
        for i in range(8):
            sid_conv = f'conv_{i}'
            UserEvent.objects.create(session_id=sid_conv, event_type='product_view', product=self.p1)
            UserEvent.objects.create(session_id=sid_conv, event_type='add_to_cart', product=self.p1)
            UserEvent.objects.create(session_id=sid_conv, event_type='checkout_start')
            UserEvent.objects.create(session_id=sid_conv, event_type='purchase', product=self.p1)

            sid_bounce = f'bounce_{i}'
            UserEvent.objects.create(session_id=sid_bounce, event_type='product_click', product=self.p3)

        call_command('train_analytics', prune_days=0)
        state = PropensityModelState.objects.get(pk=1)
        assert state.sample_count >= 16
        assert state.accuracy >= 0.75

        # Hesitant cart session should receive helpful nudge and higher score than empty session
        UserEvent.objects.create(session_id='hesitant_1', event_type='product_view', product=self.p1)
        UserEvent.objects.create(session_id='hesitant_1', event_type='add_to_cart', product=self.p1)
        UserEvent.objects.create(session_id='hesitant_1', event_type='add_to_cart', product=self.p2)
        UserEvent.objects.create(session_id='hesitant_1', event_type='remove_from_cart', product=self.p2)

        res_hesitant = self.client.get('/api/analytics/session-insight/', {'session_id': 'hesitant_1'})
        res_cold = self.client.get('/api/analytics/session-insight/', {'session_id': 'brand_new'})
        assert res_hesitant.status_code == status.HTTP_200_OK
        assert res_hesitant.data['recommended_nudge'] == 'checkout_assistance'
        assert res_hesitant.data['conversion_probability'] > res_cold.data['conversion_probability']

    def test_admin_retrain_and_dashboard_ml_insights(self):
        UserEvent.objects.create(
            session_id='dash_s1',
            event_type='search',
            metadata={'query': 'Chebe'},
        )
        UserEvent.objects.create(
            session_id='dash_s1',
            event_type='product_view',
            product=self.p2,
        )
        UserEvent.objects.create(
            session_id='dash_s1',
            event_type='add_to_cart',
            product=self.p2,
        )

        # Non-admin cannot retrain
        assert self.client.post('/api/analytics/retrain/').status_code in (
            status.HTTP_401_UNAUTHORIZED,
            status.HTTP_403_FORBIDDEN,
        )

        self.client.force_authenticate(user=self.admin)
        retrain_res = self.client.post('/api/analytics/retrain/')
        assert retrain_res.status_code == status.HTTP_200_OK

        dash_res = self.client.get('/api/dashboard/', {'days': 30})
        assert dash_res.status_code == status.HTTP_200_OK
        ml = dash_res.data['ml_insights']
        assert ml['funnel']['product_views'] == 1
        assert ml['funnel']['cart_adds'] == 1
        assert ml['top_searches'][0] == {'query': 'chebe', 'count': 1}
        assert ml['bandit_leaders'][0]['slug'] == self.p2.slug

        # Loading the dashboard never retrains, however old the models are; the daily job does.
        stale_time = timezone.now() - timedelta(days=2)
        PropensityModelState.objects.filter(pk=1).update(trained_at=stale_time)
        buyer = User.objects.create_user(username='auto_b', email='auto_b@test.com', password='pw', role='customer')
        self._create_paid_order(buyer, '200.00', self.p1)

        auto_res = self.client.get('/api/dashboard/', {'days': 30})
        assert auto_res.status_code == status.HTTP_200_OK
        assert PropensityModelState.objects.get(pk=1).trained_at == stale_time
        assert not CustomerSegment.objects.filter(user=buyer).exists()

        call_command('train_analytics')
        assert CustomerSegment.objects.filter(user=buyer).exists()

    def test_event_batch_uses_a_fixed_number_of_queries(self):
        events = [{'event_type': 'product_click', 'product_id': str(p.pk)} for p in (self.p1, self.p2, self.p3)]
        events.append({'event_type': 'product_view', 'product_slug': self.p1.slug})
        events.append({'event_type': 'product_view', 'product_slug': 'no-such-product'})
        with CaptureQueriesContext(connection) as queries:
            res = self.client.post('/api/analytics/events/', {'session_id': 'sess_batch', 'events': events}, format='json')
        assert res.data['recorded'] == 5
        assert len(queries) <= 2
        assert UserEvent.objects.filter(product=self.p1).count() == 2
        assert UserEvent.objects.filter(product=None).count() == 1

    def test_product_page_recommendations_are_cached_until_a_product_changes(self):
        params = {'product': self.p1.slug, 'limit': 2}
        first = self.client.get('/api/analytics/recommendations/', params).data
        with CaptureQueriesContext(connection) as queries:
            assert self.client.get('/api/analytics/recommendations/', params).data == first
        assert len(queries) == 0
        self.p2.is_active = False
        self.p2.save()
        slugs = [row['slug'] for row in self.client.get('/api/analytics/recommendations/', params).data['results']]
        assert self.p2.slug not in slugs
