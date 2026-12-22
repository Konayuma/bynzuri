import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework.throttling import AnonRateThrottle

from apps.users.throttles import AuthThrottle, LoginAccountThrottle

pytestmark = pytest.mark.django_db
LOGIN = '/api/auth/token/'


@pytest.fixture
def user():
    return get_user_model().objects.create_user(username='t@example.com', email='t@example.com', password='pass12345!')


def login(password, email='t@example.com', address='1.1.1.1'):
    return APIClient().post(LOGIN, {'email': email, 'password': password}, format='json', HTTP_X_FORWARDED_FOR=address)


def test_wrong_passwords_are_limited_per_account_from_any_address(user, monkeypatch):
    monkeypatch.setattr(LoginAccountThrottle, 'rate', '2/hour', raising=False)
    assert login('wrong', address='1.1.1.1').status_code == 401
    assert login('wrong', email='T@Example.com ', address='2.2.2.2').status_code == 401
    assert login('pass12345!', address='3.3.3.3').status_code == 429
    assert login('wrong', email='other@example.com', address='3.3.3.3').status_code == 401


def test_successful_logins_do_not_count(user, monkeypatch):
    monkeypatch.setattr(LoginAccountThrottle, 'rate', '1/hour', raising=False)
    for _ in range(3):
        assert login('pass12345!').status_code == 200


@pytest.mark.parametrize('body', [{}, [], {'email': None}, {'email': ['x'], 'password': 'x'}])
def test_malformed_logins_are_rejected_normally(body):
    assert APIClient().post(LOGIN, body, format='json').status_code in (400, 401)


@pytest.mark.parametrize('path', ['token/', 'register/', 'complete-signup/', 'google/', 'reset-password/'])
def test_sign_in_endpoints_have_their_own_limit(path, monkeypatch):
    monkeypatch.setattr(AuthThrottle, 'rate', '1/hour', raising=False)
    client = APIClient()
    assert client.post(f'/api/auth/{path}', {}, format='json').status_code != 429
    assert client.post(f'/api/auth/{path}', {}, format='json').status_code == 429
    assert client.get('/api/products/').status_code == 200


def test_browsing_does_not_use_up_sign_in_attempts(user, monkeypatch):
    monkeypatch.setattr(AnonRateThrottle, 'rate', '1/hour', raising=False)
    monkeypatch.setattr(AuthThrottle, 'rate', '5/hour', raising=False)
    client = APIClient()
    assert client.get('/api/products/').status_code == 200
    assert client.get('/api/products/').status_code == 429
    assert login('pass12345!', address='127.0.0.1').status_code == 200


def test_webhook_limit_is_not_raised_with_browsing():
    rates = settings.REST_FRAMEWORK['DEFAULT_THROTTLE_RATES']
    assert rates['anon'] == '1000/hour'
    assert rates['whatsapp_webhook'] == '100/hour'
