from django.apps import AppConfig


class ProductsConfig(AppConfig):
    name = 'apps.products'

    def ready(self):
        from django.db.models.signals import post_delete, post_save
        from apps.categories.models import Category
        from apps.delivery.models import DeliveryMethod, Province, Town
        from config.catalog_cache import invalidate_catalog_cache
        from .models import Product, ProductImage, SaleCampaign, StoreDiscount

        for model in (Product, ProductImage, SaleCampaign, StoreDiscount, Category, DeliveryMethod, Province, Town):
            for signal in (post_save, post_delete):
                signal.connect(invalidate_catalog_cache, sender=model, dispatch_uid='invalidate_catalog_cache')
