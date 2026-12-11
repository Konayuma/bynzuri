from django.contrib import admin
from .models import (
    CustomerSegment,
    ProductBanditStat,
    ProductSimilarity,
    PropensityModelState,
    UserEvent,
)


@admin.register(UserEvent)
class UserEventAdmin(admin.ModelAdmin):
    list_display = ('event_type', 'session_id', 'user', 'product', 'created_at')
    list_filter = ('event_type', 'created_at')
    search_fields = ('session_id', 'user__email', 'product__title')
    readonly_fields = ('id', 'created_at')


@admin.register(ProductBanditStat)
class ProductBanditStatAdmin(admin.ModelAdmin):
    list_display = ('product', 'impressions', 'clicks', 'views', 'cart_adds', 'purchases', 'updated_at')
    search_fields = ('product__title',)


@admin.register(ProductSimilarity)
class ProductSimilarityAdmin(admin.ModelAdmin):
    list_display = ('source', 'target', 'score', 'updated_at')
    search_fields = ('source__title', 'target__title')


@admin.register(CustomerSegment)
class CustomerSegmentAdmin(admin.ModelAdmin):
    list_display = ('user', 'segment', 'frequency', 'monetary', 'recency_days', 'clicks_count', 'updated_at')
    list_filter = ('segment',)
    search_fields = ('user__email',)


@admin.register(PropensityModelState)
class PropensityModelStateAdmin(admin.ModelAdmin):
    list_display = ('id', 'sample_count', 'accuracy', 'trained_at')
