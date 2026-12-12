from rest_framework import serializers
from .models import Cart, CartItem
from apps.products.serializers import ProductListSerializer


class CartItemSerializer(serializers.ModelSerializer):
    product = ProductListSerializer(read_only=True)
    total_price = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)

    class Meta:
        model = CartItem
        fields = ['id', 'product', 'selected_color', 'quantity', 'total_price']
        read_only_fields = ['id']


class CartItemCreateSerializer(serializers.Serializer):
    product = serializers.UUIDField()
    quantity = serializers.IntegerField(min_value=1, default=1)
    selected_color = serializers.CharField(max_length=60, required=False, allow_blank=True, default='')


class CartItemUpdateSerializer(serializers.ModelSerializer):
    quantity = serializers.IntegerField(min_value=1)
    class Meta:
        model = CartItem
        fields = ['quantity']


class CartSerializer(serializers.ModelSerializer):
    items = CartItemSerializer(many=True, read_only=True)
    subtotal = serializers.SerializerMethodField()
    total = serializers.SerializerMethodField()
    item_count = serializers.SerializerMethodField()

    class Meta:
        model = Cart
        fields = ['id', 'items', 'subtotal', 'total', 'item_count']

    def get_subtotal(self, obj):
        return sum(
            item.product.sale_price * item.quantity
            for item in obj.items.all()
        )

    def get_total(self, obj):
        return self.get_subtotal(obj)

    def get_item_count(self, obj):
        return sum(item.quantity for item in obj.items.all())


class CartMergeSerializer(serializers.Serializer):
    items = serializers.ListField(child=serializers.DictField(), max_length=200)
