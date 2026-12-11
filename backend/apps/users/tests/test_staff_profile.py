from django.test import Client, TestCase
from rest_framework.test import APIClient
from apps.users.models import User


class StaffProfileTest(TestCase):
    def test_staff_status_is_exposed_but_cannot_be_changed_by_user(self):
        user = User.objects.create_user(username='customer', email='customer@example.com', password='password')
        client = APIClient()
        client.force_authenticate(user)
        response = client.patch('/api/auth/profile/', {'is_staff': True, 'role': 'admin'}, format='json')
        self.assertEqual(response.status_code, 200)
        user.refresh_from_db()
        self.assertFalse(user.is_staff)
        self.assertEqual(user.role, 'customer')
        self.assertFalse(response.data['is_staff'])

    def test_cross_port_spa_login_passes_csrf_origin_check(self):
        User.objects.create_user(
            username='login@example.com',
            email='login@example.com',
            password='Password123',
            is_active=True,
            email_verified=True,
        )
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_res = csrf_client.get(
            '/api/auth/csrf/',
            HTTP_HOST='localhost:8001',
            HTTP_ORIGIN='http://localhost:5173',
        )
        self.assertEqual(csrf_res.status_code, 200)
        token = csrf_res.json()['csrfToken']

        login_res = csrf_client.post(
            '/api/auth/token/',
            data='{"email":"login@example.com","password":"Password123"}',
            content_type='application/json',
            HTTP_HOST='localhost:8001',
            HTTP_ORIGIN='http://localhost:5173',
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(login_res.status_code, 200)
        self.assertIn('access', login_res.json())
