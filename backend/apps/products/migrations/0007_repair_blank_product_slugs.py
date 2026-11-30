from django.db import migrations
from django.utils.text import slugify


def repair_blank_slugs(apps, schema_editor):
    Product = apps.get_model('products', 'Product')
    products = Product.objects.using(schema_editor.connection.alias)
    for product in products.filter(slug='').iterator():
        base = slugify(product.title)[:230] or 'product'
        candidate = base
        if products.filter(slug=candidate).exclude(pk=product.pk).exists():
            candidate = f'{base}-{product.pk.hex}'[:250]
        product.slug = candidate
        product.save(update_fields=['slug'], using=schema_editor.connection.alias)


class Migration(migrations.Migration):
    dependencies = [('products', '0006_salecampaign_show_banner')]
    operations = [migrations.RunPython(repair_blank_slugs, migrations.RunPython.noop)]
