import re
from rest_framework import serializers
from django.utils.text import slugify
from .models import Product, ProductImage

HEX_COLOR_RE = re.compile(r'^#[0-9a-fA-F]{6}$')


def normalize_color_hex(value: str) -> str:
    cleaned = (value or '').strip()
    if not cleaned:
        return ''
    if not HEX_COLOR_RE.match(cleaned):
        raise serializers.ValidationError('Enter a valid 6-digit hex colour such as #1F6885.')
    return cleaned.lower()


class ProductImageSerializer(serializers.ModelSerializer):
    width = serializers.SerializerMethodField()
    height = serializers.SerializerMethodField()
    srcset = serializers.SerializerMethodField()
    srcset_avif = serializers.SerializerMethodField()
    thumbnail = serializers.SerializerMethodField()

    class Meta:
        model = ProductImage
        fields = [
            'id', 'image', 'alt_text', 'color_name', 'color_hex',
            'is_primary', 'sort_order', 'width', 'height', 'srcset', 'srcset_avif', 'thumbnail',
        ]

    def _url(self, obj, name):
        url = obj.image.storage.url(name)
        request = self.context.get('request')
        return request.build_absolute_uri(url) if request and url.startswith('/') else url

    def _sources(self, obj, fmt):
        files = (obj.variants or {}).get(fmt) or {}
        sources = {int(width): self._url(obj, name) for width, name in files.items()}
        if fmt == 'webp' and obj.image and obj.variants.get('width'):
            sources[int(obj.variants['width'])] = self._url(obj, obj.image.name)
        return sorted(sources.items())

    def _srcset(self, obj, fmt):
        return ', '.join(f'{url} {width}w' for width, url in self._sources(obj, fmt)) or None

    def get_width(self, obj):
        return (obj.variants or {}).get('width')

    def get_height(self, obj):
        return (obj.variants or {}).get('height')

    def get_srcset(self, obj):
        return self._srcset(obj, 'webp')

    def get_srcset_avif(self, obj):
        return self._srcset(obj, 'avif')

    def get_thumbnail(self, obj):
        sources = self._sources(obj, 'webp')
        return sources[0][1] if sources else None


class ProductListSerializer(serializers.ModelSerializer):
    images = ProductImageSerializer(many=True, read_only=True)
    category_name = serializers.CharField(source='category.name', read_only=True)
    category_slug = serializers.CharField(source='category.slug', read_only=True)

    class Meta:
        model = Product
        fields = [
            'id', 'category', 'category_name', 'category_slug', 'title', 'slug',
            'price', 'discount_percent', 'effective_discount_percent', 'sale_price', 'stock', 'is_in_stock', 'images',
            'rating', 'review_count', 'created_at'
        ]


class ProductDetailSerializer(serializers.ModelSerializer):
    images = ProductImageSerializer(many=True, read_only=True)
    category_name = serializers.CharField(source='category.name', read_only=True)
    category_slug = serializers.CharField(source='category.slug', read_only=True)

    class Meta:
        model = Product
        fields = [
            'id', 'category', 'category_name', 'category_slug', 'title', 'slug',
            'description', 'price', 'discount_percent', 'effective_discount_percent', 'sale_price', 'stock', 'is_in_stock', 'is_active', 'is_featured', 'images',
            'rating', 'review_count', 'created_at', 'updated_at'
        ]


class ProductCreateSerializer(serializers.ModelSerializer):
    discount_percent = serializers.DecimalField(max_digits=5, decimal_places=2, min_value=0, max_value=100, required=False)
    slug = serializers.CharField(required=False, allow_blank=True, max_length=250)
    description = serializers.CharField(required=False, allow_blank=True)
    images = ProductImageSerializer(many=True, read_only=True, required=False)

    class Meta:
        model = Product
        fields = [
            'id', 'category', 'title', 'slug', 'description', 'price', 'discount_percent', 'stock',
            'is_active', 'is_featured', 'images',
        ]
        read_only_fields = ['id']

    def _unique_slug(self, base_slug: str) -> str:
        candidate = base_slug[:250]
        suffix = 2
        qs = Product.objects.all()
        if self.instance:
            qs = qs.exclude(id=self.instance.id)
        while qs.filter(slug=candidate).exists():
            tail = f'-{suffix}'
            candidate = f'{base_slug[:250 - len(tail)]}{tail}'
            suffix += 1
        return candidate

    def validate(self, attrs):
        raw_slug = (attrs.get('slug') or '').strip()
        if self.instance and 'slug' in attrs and not raw_slug:
            attrs['slug'] = self.instance.slug
            return attrs

        if raw_slug:
            normalized = slugify(raw_slug)[:250]
            if not normalized:
                raise serializers.ValidationError({'slug': 'Enter letters or numbers for the product URL link.'})
            attrs['slug'] = self.validate_slug(normalized)
        elif not self.instance or not self.instance.slug:
            base_slug = slugify(attrs.get('title', ''))[:250]
            if not base_slug:
                raise serializers.ValidationError({'title': 'Use a title containing letters or numbers for the product URL.'})
            attrs['slug'] = self._unique_slug(base_slug)
        return attrs

    def validate_slug(self, value):
        if not value:
            return value
        qs = Product.objects.filter(slug=value)
        if self.instance:
            qs = qs.exclude(id=self.instance.id)
        if qs.exists():
            raise serializers.ValidationError('Another product already uses this URL slug. Leave Slug blank to create a unique one automatically.')
        return value


class ProductImageCreateSerializer(serializers.ModelSerializer):
    color_name = serializers.CharField(max_length=60, required=False, allow_blank=True, default='')
    color_hex = serializers.CharField(max_length=7, required=False, allow_blank=True, default='')

    class Meta:
        model = ProductImage
        fields = ['id', 'image', 'alt_text', 'color_name', 'color_hex', 'is_primary', 'sort_order']
        read_only_fields = ['id']

    def validate_color_name(self, value):
        return (value or '').strip()

    def validate_color_hex(self, value):
        return normalize_color_hex(value)


class ProductImageUpdateSerializer(serializers.ModelSerializer):
    color_name = serializers.CharField(max_length=60, required=False, allow_blank=True)
    color_hex = serializers.CharField(max_length=7, required=False, allow_blank=True)

    class Meta:
        model = ProductImage
        fields = ['alt_text', 'color_name', 'color_hex', 'is_primary', 'sort_order']

    def validate_color_name(self, value):
        return (value or '').strip()

    def validate_color_hex(self, value):
        return normalize_color_hex(value)
