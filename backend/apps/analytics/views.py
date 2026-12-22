import json
from django.db.models import DecimalField, Q, Subquery, Value
from django.db.models.functions import Coalesce
from django.utils import timezone
from rest_framework import permissions, status, throttling, views
from rest_framework.parsers import BaseParser, JSONParser
from rest_framework.response import Response

from apps.products.models import Product, SaleCampaign, StoreDiscount
from apps.products.serializers import ProductListSerializer
from config.catalog_cache import cached_payload
from .ml import (
    predict_session_propensity,
    recommend_product_ids,
    train_all_models,
)
from .models import UserEvent
from .serializers import EventBatchSerializer


class PlainTextJSONParser(BaseParser):
    """Support navigator.sendBeacon payloads sent with text/plain content type."""

    media_type = 'text/plain'

    def parse(self, stream, media_type=None, parser_context=None):
        raw = stream.read().decode('utf-8', errors='replace').strip()
        if not raw:
            return {}
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return {}


class AnalyticsEventThrottle(throttling.AnonRateThrottle):
    scope = 'analytics_events'


def _annotated_active_products():
    queryset = Product.objects.filter(is_active=True).select_related('category').prefetch_related('images')
    decimal = DecimalField(max_digits=5, decimal_places=2)
    queryset = queryset.annotate(
        store_discount=Coalesce(
            Subquery(StoreDiscount.objects.filter(pk=1).values('percent')[:1]),
            Value(0, output_field=decimal),
        )
    )
    today = timezone.localdate()
    queryset = queryset.annotate(
        campaign_discount=Coalesce(
            Subquery(
                SaleCampaign.objects.filter(
                    pk=1, enabled=True, starts_on__lte=today, ends_on__gte=today
                ).values('percent')[:1]
            ),
            Value(0, output_field=decimal),
        )
    )
    return queryset


class EventIngestView(views.APIView):
    """Lightweight single or batched behavioral event collector."""

    permission_classes = [permissions.AllowAny]
    parser_classes = [JSONParser, PlainTextJSONParser]
    throttle_classes = [AnalyticsEventThrottle]

    def post(self, request):
        serializer = EventBatchSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        items = serializer.validated_data['events']

        requested_ids = {item['product_id'] for item in items if item.get('product_id')}
        requested_slugs = {item['product_slug'] for item in items if item.get('product_slug')}

        slug_to_id = {}
        if requested_ids or requested_slugs:
            slug_to_id = dict(
                Product.objects.filter(Q(id__in=requested_ids) | Q(slug__in=requested_slugs))
                .values_list('slug', 'id')
            )
        valid_ids = set(slug_to_id.values())

        auth_user = request.user if getattr(request.user, 'is_authenticated', False) else None
        records = []
        for item in items:
            pid = item.get('product_id')
            if pid and pid not in valid_ids:
                pid = None
            if not pid and item.get('product_slug'):
                pid = slug_to_id.get(item['product_slug'])

            records.append(
                UserEvent(
                    session_id=item['session_id'],
                    user=auth_user,
                    event_type=item['event_type'],
                    product_id=pid,
                    metadata=item['metadata'],
                )
            )

        created = UserEvent.objects.bulk_create(records)
        return Response({'recorded': len(created)}, status=status.HTTP_202_ACCEPTED)


class RecommendationsView(views.APIView):
    """Item-to-item similarity & Thompson Sampling personalized recommendations."""

    permission_classes = [permissions.AllowAny]

    def get(self, request):
        product_slug = (request.query_params.get('product') or '').strip() or None
        session_id = (request.query_params.get('session_id') or '').strip()[:64] or None
        try:
            limit = int(request.query_params.get('limit', 4))
        except (TypeError, ValueError):
            limit = 4

        known = request.query_params['known'].split(',')[:12] if 'known' in request.query_params else None
        if product_slug:
            # Product-page suggestions are the same for every visitor.
            key = f'similar:{request.build_absolute_uri("/")}:{product_slug}:{limit}:{known}'
            return Response(cached_payload(key, lambda: self._recommend(request, product_slug, None, limit, known)))
        return Response(self._recommend(request, None, session_id, limit, known))

    def _recommend(self, request, product_slug, session_id, limit, known):
        products = recommend_product_ids(
            Product.objects.filter(is_active=True).only('id', 'stock'),
            product_slug=product_slug,
            session_id=session_id,
            user=request.user,
            limit=limit,
        )
        ids = [str(product.pk) for product in products]
        missing = [pk for pk in ids if pk not in (known or ())]
        details = _annotated_active_products().in_bulk(missing)
        ordered = [details[product.pk] for product in products if product.pk in details]
        data = ProductListSerializer(ordered, many=True, context={'request': request}).data
        if known is not None:
            return {'ids': ids, 'results': data}
        return {'results': data}


class SessionInsightView(views.APIView):
    """Real-time (<1ms) Logistic Regression conversion propensity & nudge check."""

    permission_classes = [permissions.AllowAny]

    def get(self, request):
        session_id = (request.query_params.get('session_id') or '').strip()[:64]
        result = predict_session_propensity(session_id=session_id, user=request.user)
        return Response(result)


class RetrainModelsView(views.APIView):
    """Admin-only trigger to recompute clusters, similarities, bandit stats, and SGD weights."""

    permission_classes = [permissions.IsAdminUser]

    def post(self, request):
        summary = train_all_models()
        return Response(summary, status=status.HTTP_200_OK)
