from collections import Counter
from datetime import datetime, time, timedelta
from decimal import Decimal

from django.db.models import Avg, Sum, Count, F, DecimalField, ExpressionWrapper
from django.db.models.functions import TruncDate
from django.utils import timezone
from rest_framework import views, permissions
from rest_framework.response import Response
from apps.analytics.ml import ELIGIBLE_ORDER_STATUSES, bandit_score
from apps.analytics.models import (
    CustomerSegment,
    ProductBanditStat,
    PropensityModelState,
    UserEvent,
)
from apps.orders.models import Order, OrderItem
from apps.products.models import Product
from apps.users.models import User


SEGMENT_LABELS = dict(CustomerSegment.SEGMENT_CHOICES)


def _build_ml_insights(period_start, period_end, period_orders_count: int) -> dict:
    # Models are trained by the daily `train_analytics` job or the admin's retrain button, never here.
    period_events = UserEvent.objects.filter(created_at__gte=period_start, created_at__lt=period_end)
    event_counts = {
        row['event_type']: row['c']
        for row in period_events.values('event_type').annotate(c=Count('id'))
    }
    unique_sessions = period_events.values('session_id').distinct().count()

    views_count = event_counts.get('product_view', 0)
    clicks_count = event_counts.get('product_click', 0)
    cart_adds_count = event_counts.get('add_to_cart', 0)
    checkouts_count = event_counts.get('checkout_start', 0)
    purchases_count = max(period_orders_count, event_counts.get('purchase', 0))

    top_of_funnel = max(views_count, clicks_count, unique_sessions)
    cart_rate = round((cart_adds_count / top_of_funnel) * 100, 1) if top_of_funnel else 0.0
    conversion_rate = round((purchases_count / top_of_funnel) * 100, 1) if top_of_funnel else 0.0

    segment_rows = (
        CustomerSegment.objects.values('segment')
        .annotate(
            count=Count('id'),
            avg_spend=Avg('monetary'),
            avg_orders=Avg('frequency'),
            avg_clicks=Avg('clicks_count'),
        )
        .order_by('-count', 'segment')
    )
    customer_segments = [
        {
            'segment': row['segment'],
            'label': SEGMENT_LABELS.get(row['segment'], row['segment']),
            'count': row['count'],
            'avg_spend': round(float(row['avg_spend'] or 0), 2),
            'avg_orders': round(float(row['avg_orders'] or 0), 1),
            'avg_clicks': round(float(row['avg_clicks'] or 0), 1),
        }
        for row in segment_rows
    ]

    search_terms: Counter[str] = Counter()
    for meta in period_events.filter(event_type='search').values_list('metadata', flat=True)[:1000]:
        if isinstance(meta, dict):
            q = str(meta.get('query') or '').strip().lower()
            if q:
                search_terms[q] += 1
    top_searches = [
        {'query': term, 'count': count}
        for term, count in search_terms.most_common(5)
    ]

    bandit_stats = list(
        ProductBanditStat.objects.filter(product__is_active=True)
        .select_related('product')
        .only('impressions', 'clicks', 'views', 'cart_adds', 'purchases', 'product__title', 'product__slug')
    )
    scored_bandits = [
        (
            bandit_score(stat, deterministic=True),
            stat,
        )
        for stat in bandit_stats
        if (stat.clicks + stat.views + stat.cart_adds + stat.purchases) > 0
    ]
    scored_bandits.sort(key=lambda item: -item[0])
    bandit_leaders = [
        {
            'title': stat.product.title,
            'slug': stat.product.slug,
            'views': stat.views,
            'clicks': stat.clicks,
            'cart_adds': stat.cart_adds,
            'purchases': stat.purchases,
            'score': round(score * 100, 1),
        }
        for score, stat in scored_bandits[:5]
    ]

    propensity = PropensityModelState.objects.filter(pk=1).first()
    propensity_info = {
        'sample_count': propensity.sample_count if propensity else 0,
        'accuracy': round((propensity.accuracy if propensity else 1.0) * 100, 1),
        'trained_at': propensity.trained_at.isoformat() if propensity else None,
        'mode': 'trained_sgd' if (propensity and propensity.sample_count >= 10) else 'calibrated_prior',
    }

    return {
        'funnel': {
            'unique_sessions': unique_sessions,
            'product_clicks': clicks_count,
            'product_views': views_count,
            'cart_adds': cart_adds_count,
            'checkouts': checkouts_count,
            'purchases': purchases_count,
            'cart_rate': cart_rate,
            'conversion_rate': conversion_rate,
        },
        'customer_segments': customer_segments,
        'top_searches': top_searches,
        'bandit_leaders': bandit_leaders,
        'propensity_model': propensity_info,
    }


class DashboardView(views.APIView):
    permission_classes = [permissions.IsAdminUser]

    def get(self, request):
        try:
            days = int(request.query_params.get('days', 30))
        except (TypeError, ValueError):
            days = 0
        if days not in (7, 30, 90):
            return Response({'detail': 'Choose a period of 7, 30, or 90 days.'}, status=400)

        today = timezone.localdate()
        start = today - timedelta(days=days - 1)
        # Plain timestamp bounds can use the created_at indexes; created_at__date cannot.
        period_start = timezone.make_aware(datetime.combine(start, time.min))
        period_end = timezone.make_aware(datetime.combine(today + timedelta(days=1), time.min))
        period_orders = Order.objects.filter(
            status__in=ELIGIBLE_ORDER_STATUSES, created_at__gte=period_start, created_at__lt=period_end)
        daily = period_orders.annotate(day=TruncDate('created_at')).values('day').annotate(
            revenue=Sum('grand_total'), orders=Count('id')
        )
        by_day = {row['day']: row for row in daily}
        sales_history = [
            {'date': day.isoformat(), 'revenue': by_day.get(day, {}).get('revenue', Decimal('0.00')),
             'orders': by_day.get(day, {}).get('orders', 0)}
            for day in (start + timedelta(days=i) for i in range(days))
        ]
        period_revenue = sum((day['revenue'] for day in sales_history), Decimal('0.00'))
        period_orders_count = sum(day['orders'] for day in sales_history)
        line_total = ExpressionWrapper(F('quantity') * F('price_at_purchase'), output_field=DecimalField(max_digits=20, decimal_places=2))
        top_products = list(OrderItem.objects.filter(order__in=period_orders).values('product_title').annotate(
            units=Sum('quantity'), revenue=Sum(line_total)
        ).order_by('-revenue', 'product_title')[:5])

        total_products = Product.objects.filter(is_active=True).count()
        total_customers = User.objects.filter(role='customer', is_active=True).count()

        status_rows = list(Order.objects.values('status').annotate(count=Count('id'), revenue=Sum('grand_total')))
        orders_by_status = [{'status': row['status'], 'count': row['count']} for row in status_rows]
        total_orders = sum(row['count'] for row in status_rows)
        total_revenue = sum(row['revenue'] for row in status_rows if row['status'] in ELIGIBLE_ORDER_STATUSES)

        recent_orders = Order.objects.order_by('-created_at')[:5].values(
            'id', 'status', 'grand_total', 'created_at'
        )

        low_stock = Product.objects.filter(is_active=True, stock__lte=5).values(
            'id', 'title', 'stock'
        )[:10]

        return Response({
            'revenue': total_revenue,
            'orders': total_orders,
            'products': total_products,
            'customers': total_customers,
            'orders_by_status': orders_by_status,
            'recent_orders': recent_orders,
            'low_stock': low_stock,
            'period_days': days,
            'period_revenue': period_revenue,
            'period_orders': period_orders_count,
            'sales_history': sales_history,
            'top_products': top_products,
            'ml_insights': _build_ml_insights(period_start, period_end, period_orders_count),
        })
