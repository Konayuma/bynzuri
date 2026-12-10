from django.core.management.base import BaseCommand

from apps.products.models import ProductImage
from apps.products.signals import build_variants, delete_variants


class Command(BaseCommand):
    help = 'Create card- and phone-sized WebP/AVIF copies for product images that lack them.'

    def add_arguments(self, parser):
        parser.add_argument('--force', action='store_true', help='Rebuild variants for every image.')

    def handle(self, *args, force=False, **options):
        images = ProductImage.objects.exclude(image='')
        done = failed = 0
        for item in images.iterator():
            if item.variants and not force:
                continue
            storage = item.image.storage
            try:
                with storage.open(item.image.name, 'rb') as source:
                    variants = build_variants(source, storage, item.image.name)
            except Exception as exc:
                failed += 1
                self.stderr.write(f'{item.image.name}: {exc}')
                continue
            old = item.variants
            ProductImage.objects.filter(pk=item.pk).update(variants=variants)
            if old:
                delete_variants(storage, old)
            done += 1
        self.stdout.write(self.style.SUCCESS(f'Created variants for {done} image(s); {failed} failed.'))
