import io
import logging
import tempfile
from unittest.mock import patch
from PIL import Image
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings

from apps.categories.models import Category
from apps.products.models import Product, ProductImage


def make_test_png(name='sample.png'):
    buf = io.BytesIO()
    Image.new('RGB', (100, 100), color=(200, 100, 120)).save(buf, format='PNG')
    return SimpleUploadedFile(name, buf.getvalue(), content_type='image/png')


class ProductImageOptimizationTests(TestCase):
    def setUp(self):
        self._media_dir = tempfile.TemporaryDirectory()
        self._override = override_settings(MEDIA_ROOT=self._media_dir.name)
        self._override.enable()
        self.addCleanup(self._override.disable)
        self.addCleanup(self._media_dir.cleanup)

        self.category = Category.objects.create(name='Oils', slug='oils')
        self.product = Product.objects.create(
            category=self.category,
            title='Glow Oil',
            slug='glow-oil',
            description='Nourishing oil',
            price='120.00',
            stock=5,
        )

    def test_metadata_update_does_not_reoptimize_committed_image(self):
        img = ProductImage.objects.create(
            product=self.product,
            image=make_test_png(),
            alt_text='Initial alt',
        )
        self.assertTrue(img.image.name.endswith('.webp'))

        with patch('apps.products.signals.optimize_image') as mock_opt:
            img.alt_text = 'Updated alt'
            img.sort_order = 2
            img.save()
            mock_opt.assert_not_called()

    def test_transparent_upload_remains_transparent_after_optimization(self):
        buf = io.BytesIO()
        Image.new('RGBA', (20, 20), (0, 0, 0, 0)).save(buf, format='PNG')
        image = ProductImage.objects.create(
            product=self.product,
            image=SimpleUploadedFile('transparent.png', buf.getvalue(), content_type='image/png'),
        )
        with image.image.open('rb') as saved:
            optimized = Image.open(saved)
            self.assertEqual(optimized.getpixel((0, 0))[3], 0)

    def test_optimization_failure_logs_warning_instead_of_silent_pass(self):
        with patch('apps.products.signals.optimize_image', side_effect=RuntimeError('corrupt image')):
            with self.assertLogs('apps.products.models', level=logging.WARNING) as cm:
                ProductImage.objects.create(
                    product=self.product,
                    image=make_test_png('bad.png'),
                )
        self.assertTrue(any('Failed to optimize product image' in msg for msg in cm.output))


class ProductImageVariantTests(TestCase):
    def setUp(self):
        self._media_dir = tempfile.TemporaryDirectory()
        self._override = override_settings(MEDIA_ROOT=self._media_dir.name)
        self._override.enable()
        self.addCleanup(self._override.disable)
        self.addCleanup(self._media_dir.cleanup)
        category = Category.objects.create(name='Oils', slug='oils')
        self.product = Product.objects.create(
            category=category, title='Glow Oil', slug='glow-oil',
            description='Nourishing oil', price='120.00', stock=5,
        )

    def upload(self, width=1600, height=1200):
        buf = io.BytesIO()
        Image.new('RGB', (width, height), color=(200, 100, 120)).save(buf, format='JPEG')
        return ProductImage.objects.create(
            product=self.product,
            image=SimpleUploadedFile('photo.jpg', buf.getvalue(), content_type='image/jpeg'),
        )

    def test_upload_creates_card_and_phone_sized_variants(self):
        from apps.products.signals import avif_supported
        image = self.upload()
        self.assertEqual((image.variants['width'], image.variants['height']), (1200, 900))
        self.assertEqual(sorted(image.variants['webp']), ['320', '640'])
        for width, name in image.variants['webp'].items():
            with image.image.storage.open(name, 'rb') as saved:
                self.assertEqual(Image.open(saved).width, int(width))
        if avif_supported():
            self.assertEqual(sorted(image.variants['avif'], key=int), ['320', '640', '1200'])

    def test_small_upload_is_not_upscaled(self):
        image = self.upload(width=300, height=400)
        self.assertEqual(image.variants['webp'], {})
        self.assertEqual(image.variants['width'], 300)

    def test_api_exposes_srcsets_and_thumbnail(self):
        from rest_framework.test import APIClient
        self.upload()
        data = APIClient().get('/api/products/glow-oil/').data['images'][0]
        self.assertIn(' 320w', data['srcset'])
        self.assertIn(' 1200w', data['srcset'])
        self.assertTrue(data['thumbnail'].endswith('-w320.webp'))
        self.assertEqual(data['width'], 1200)

    def test_variant_failure_keeps_main_image(self):
        with patch('apps.products.signals.build_variants', side_effect=RuntimeError('boom')):
            with self.assertLogs('apps.products.models', level=logging.WARNING):
                image = self.upload()
        self.assertTrue(image.image.name.endswith('.webp'))
        self.assertEqual(image.variants, {})

    def test_deleting_image_removes_variants(self):
        from django.contrib.auth import get_user_model
        from rest_framework.test import APIClient
        image = self.upload()
        names = list(image.variants['webp'].values())
        admin = get_user_model().objects.create_superuser(username='admin@example.com', email='admin@example.com', password='pass12345!')
        client = APIClient()
        client.force_authenticate(admin)
        response = client.delete(f'/api/products/glow-oil/images/{image.id}/')
        self.assertEqual(response.status_code, 204)
        for name in names:
            self.assertFalse(image.image.storage.exists(name))

    def test_backfill_command_creates_missing_variants(self):
        from django.core.management import call_command
        image = self.upload()
        ProductImage.objects.filter(pk=image.pk).update(variants={})
        call_command('generate_image_variants', stdout=io.StringIO())
        image.refresh_from_db()
        self.assertEqual(sorted(image.variants['webp']), ['320', '640'])
