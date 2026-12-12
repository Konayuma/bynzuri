from rest_framework import views, status
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.shortcuts import get_object_or_404
from django.db import transaction
from django.db.models import Sum
from .models import Cart, CartItem
from apps.products.models import Product, apply_current_discounts
from .serializers import (
    CartSerializer, CartItemSerializer,
    CartItemCreateSerializer, CartItemUpdateSerializer,
    CartMergeSerializer
)


def get_or_create_cart(user):
    cart, _ = Cart.objects.get_or_create(user=user)
    return cart


def _prefetch_cart_items(cart):
    cart_items_qs = cart.items.select_related('product', 'product__category').prefetch_related('product__images').all()
    if cart_items_qs:
        apply_current_discounts(item.product for item in cart_items_qs)
    cart._prefetched_objects_cache = getattr(cart, '_prefetched_objects_cache', {})
    cart._prefetched_objects_cache['items'] = cart_items_qs
    return cart


def resolve_product_color(product: Product, requested_color: str) -> tuple[str | None, str | None]:
    raw = (requested_color or '').strip()
    available = []
    seen = set()
    for cname in product.images.exclude(color_name='').order_by('sort_order', 'created_at').values_list('color_name', flat=True):
        cleaned = (cname or '').strip()
        if cleaned and cleaned.lower() not in seen:
            seen.add(cleaned.lower())
            available.append(cleaned)

    if not available:
        return '', None
    if not raw:
        return available[0], None
    for option in available:
        if option.lower() == raw.lower():
            return option, None
    return None, 'Please choose an available colour option.'


class CartDetailView(views.APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        cart = _prefetch_cart_items(get_or_create_cart(request.user))
        serializer = CartSerializer(cart)
        return Response(serializer.data)


class CartAddItemView(views.APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request):
        serializer = CartItemCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        cart = get_or_create_cart(request.user)
        cart = Cart.objects.select_for_update().get(pk=cart.pk)
        product = get_object_or_404(Product.objects.select_for_update(), id=serializer.validated_data['product'])

        resolved_color, color_error = resolve_product_color(product, serializer.validated_data.get('selected_color', ''))
        if color_error:
            return Response({'detail': color_error}, status=400)

        existing = CartItem.objects.filter(cart=cart, product=product, selected_color=resolved_color).first()
        other_qty = (
            CartItem.objects.filter(cart=cart, product=product)
            .exclude(selected_color=resolved_color)
            .aggregate(total=Sum('quantity'))['total']
            or 0
        )
        desired_for_color = serializer.validated_data['quantity'] + (existing.quantity if existing else 0)
        if not product.is_active or (other_qty + desired_for_color) > product.stock:
            return Response({'detail': 'This product is unavailable in the requested quantity.'}, status=400)

        item, created = CartItem.objects.get_or_create(
            cart=cart,
            product=product,
            selected_color=resolved_color,
            defaults={'quantity': serializer.validated_data['quantity']}
        )

        if not created:
            item.quantity += serializer.validated_data['quantity']
            item.save()

        _prefetch_cart_items(cart)
        cart_serializer = CartSerializer(cart)
        return Response(cart_serializer.data, status=status.HTTP_201_CREATED)


class CartItemDetailView(views.APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def patch(self, request, item_id):
        cart = get_or_create_cart(request.user)
        cart = Cart.objects.select_for_update().get(pk=cart.pk)
        item = get_object_or_404(CartItem, id=item_id, cart=cart)

        serializer = CartItemUpdateSerializer(item, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        product = Product.objects.select_for_update().get(pk=item.product_id)
        other_qty = (
            CartItem.objects.filter(cart=cart, product=product)
            .exclude(pk=item.pk)
            .aggregate(total=Sum('quantity'))['total']
            or 0
        )
        new_qty = serializer.validated_data.get('quantity', item.quantity)
        if not product.is_active or (other_qty + new_qty) > product.stock:
            return Response({'detail': 'This product is unavailable in the requested quantity.'}, status=400)
        serializer.save()

        _prefetch_cart_items(cart)
        cart_serializer = CartSerializer(cart)
        return Response(cart_serializer.data)

    def delete(self, request, item_id):
        cart = get_or_create_cart(request.user)
        item = get_object_or_404(CartItem, id=item_id, cart=cart)
        item.delete()

        _prefetch_cart_items(cart)
        cart_serializer = CartSerializer(cart)
        return Response(cart_serializer.data)


class CartMergeView(views.APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request):
        serializer = CartMergeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        cart = get_or_create_cart(request.user)
        cart = Cart.objects.select_for_update().get(pk=cart.pk)
        skipped = []

        indexed_items = list(enumerate(serializer.validated_data['items']))
        for index, raw_item in sorted(indexed_items, key=lambda entry: str(entry[1].get('product', ''))):
            item_serializer = CartItemCreateSerializer(data=raw_item)
            if not item_serializer.is_valid():
                skipped.append({'index': index, 'reason': 'Invalid product or quantity.'})
                continue
            item_data = item_serializer.validated_data
            product = Product.objects.select_for_update().filter(id=item_data['product']).first()
            if not product:
                skipped.append({'index': index, 'reason': 'Product no longer exists.'})
                continue
            resolved_color, color_error = resolve_product_color(product, item_data.get('selected_color', ''))
            if color_error:
                skipped.append({'index': index, 'reason': color_error})
                continue
            existing = CartItem.objects.filter(cart=cart, product=product, selected_color=resolved_color).first()
            other_qty = (
                CartItem.objects.filter(cart=cart, product=product)
                .exclude(selected_color=resolved_color)
                .aggregate(total=Sum('quantity'))['total']
                or 0
            )
            desired = max(item_data['quantity'], existing.quantity if existing else 0)
            if not product.is_active or (other_qty + desired) > product.stock:
                skipped.append({'index': index, 'reason': 'Product is unavailable in the requested quantity.'})
                continue
            item, created = CartItem.objects.get_or_create(
                cart=cart,
                product=product,
                selected_color=resolved_color,
                defaults={'quantity': item_data['quantity']}
            )
            if not created and item_data['quantity'] > item.quantity:
                item.quantity = item_data['quantity']
                item.save()

        _prefetch_cart_items(cart)
        cart_serializer = CartSerializer(cart)
        return Response({**cart_serializer.data, 'skipped': skipped})
