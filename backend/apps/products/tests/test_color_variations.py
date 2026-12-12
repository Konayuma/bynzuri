import io
from decimal import Decimal
import pytest
from PIL import Image
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework import status
from rest_framework.test import APIClient

from apps.categories.models import Category
from apps.delivery.models import DeliveryMethod
from apps.orders.models import OrderEmail
from apps.products.models import Product, ProductImage

User = get_user_model()


def _make_test_image(name='bonnet.png', rgb=(31, 104, 133)):
    buf = io.BytesIO()
    Image.new('RGB', (64, 64), color=rgb).save(buf, format='PNG')
    buf.seek(0)
    return SimpleUploadedFile(name, buf.read(), content_type='image/png')


@pytest.mark.django_db
class TestColorVariationsFlow:
    def setup_method(self):
        self.client = APIClient()
        self.admin = User.objects.create_superuser(
            username='bonnet_admin', email='bonnet_admin@test.com', password='pw'
        )
        self.customer = User.objects.create_user(
            username='bonnet_buyer',
            email='bonnet_buyer@test.com',
            password='pw',
            is_active=True,
            email_verified=True,
        )
        self.category = Category.objects.create(name='Accessories', slug='accessories')
        self.bonnet = Product.objects.create(
            category=self.category,
            title='Satin Bonnet',
            slug='satin-bonnet',
            description='Double-lined satin bonnet',
            price=Decimal('120.00'),
            stock=3,
        )
        self.delivery = DeliveryMethod.objects.create(
            name='Lusaka Courier',
            description='1-2 days',
            price=Decimal('35.00'),
            estimated_days='1-2 days',
            is_active=True,
        )

    def test_admin_uploads_and_patches_color_variations_and_customer_orders_multiple_colors(self, settings, tmp_path):
        settings.MEDIA_ROOT = tmp_path
        self.client.force_authenticate(user=self.admin)

        res_teal = self.client.post(
            f'/api/products/{self.bonnet.slug}/images/',
            {
                'image': _make_test_image('teal.png', (31, 104, 133)),
                'alt_text': 'Satin Bonnet — Teal',
                'color_name': 'Teal',
                'color_hex': '#1F6885',
                'is_primary': 'true',
                'sort_order': '0',
            },
            format='multipart',
        )
        assert res_teal.status_code == status.HTTP_201_CREATED
        assert res_teal.data['color_name'] == 'Teal'
        assert res_teal.data['color_hex'] == '#1f6885'

        res_fuchsia = self.client.post(
            f'/api/products/{self.bonnet.slug}/images/',
            {
                'image': _make_test_image('fuchsia.png', (216, 44, 110)),
                'alt_text': 'Satin Bonnet',
                'is_primary': 'false',
                'sort_order': '1',
            },
            format='multipart',
        )
        assert res_fuchsia.status_code == status.HTTP_201_CREATED

        # Patch existing image with Fuchsia colour metadata
        patch_res = self.client.patch(
            f"/api/products/{self.bonnet.slug}/images/{res_fuchsia.data['id']}/",
            {'color_name': 'Fuchsia', 'color_hex': '#d82c6e'},
            format='json',
        )
        assert patch_res.status_code == status.HTTP_200_OK
        assert patch_res.data['color_name'] == 'Fuchsia'

        ProductImage.objects.create(
            product=self.bonnet,
            image=_make_test_image('bronze.png', (194, 152, 126)),
            alt_text='Satin Bonnet — Bronze',
            color_name='Bronze',
            color_hex='#c2987e',
            sort_order=2,
        )

        # Customer adds 1 Teal and 1 Fuchsia to the same cart
        self.client.force_authenticate(user=self.customer)
        add_1 = self.client.post(
            '/api/cart/add/',
            {'product': str(self.bonnet.id), 'quantity': 1, 'selected_color': 'Teal'},
            format='json',
        )
        assert add_1.status_code == status.HTTP_201_CREATED

        add_2 = self.client.post(
            '/api/cart/add/',
            {'product': str(self.bonnet.id), 'quantity': 1, 'selected_color': 'Fuchsia'},
            format='json',
        )
        assert add_2.status_code == status.HTTP_201_CREATED
        assert len(add_2.data['items']) == 2
        assert add_2.data['item_count'] == 2

        # Unknown colour is rejected
        bad_color = self.client.post(
            '/api/cart/add/',
            {'product': str(self.bonnet.id), 'quantity': 1, 'selected_color': 'Lime'},
            format='json',
        )
        assert bad_color.status_code == status.HTTP_400_BAD_REQUEST

        # Combined quantity across colours cannot exceed product.stock (3)
        over_stock = self.client.post(
            '/api/cart/add/',
            {'product': str(self.bonnet.id), 'quantity': 2, 'selected_color': 'Bronze'},
            format='json',
        )
        assert over_stock.status_code == status.HTTP_400_BAD_REQUEST

        # Checkout creates distinct OrderItems with colour titles and decrements combined stock
        order_res = self.client.post(
            '/api/orders/',
            {
                'province': 'Lusaka',
                'town': 'Lusaka',
                'street_address': '15 Twin Palm Rd',
                'phone': '0971234567',
                'delivery_method': str(self.delivery.id),
                'payment_method': 'mtn_momo',
            },
            format='json',
        )
        assert order_res.status_code == status.HTTP_201_CREATED
        titles = sorted(i['product_title'] for i in order_res.data['items'])
        assert titles == ['Satin Bonnet (Fuchsia)', 'Satin Bonnet (Teal)']

        self.bonnet.refresh_from_db()
        assert self.bonnet.stock == 1

        owner_mail = OrderEmail.objects.filter(order_id=order_res.data['id'], event='owner_order').first()
        assert owner_mail is not None
        email_titles = sorted(item['title'] for item in owner_mail.payload['items'])
        assert email_titles == ['Satin Bonnet (Fuchsia)', 'Satin Bonnet (Teal)']

    def test_duplicate_title_with_blank_slug_autogenerates_unique_slug(self):
        self.client.force_authenticate(user=self.admin)
        res = self.client.post(
            '/api/products/',
            {
                'category': str(self.category.id),
                'title': 'Satin Bonnet',
                'slug': '',
                'description': 'Second listing',
                'price': '125.00',
                'discount_percent': '0',
                'stock': 4,
                'is_active': True,
                'is_featured': False,
            },
            format='json',
        )
        assert res.status_code == status.HTTP_201_CREATED
        assert res.data['slug'] == 'satin-bonnet-2'
