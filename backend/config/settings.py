import os
from pathlib import Path
from datetime import timedelta

import dj_database_url
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY', 'django-insecure-dev-key-change-in-production')
DEBUG = os.environ.get('DJANGO_DEBUG', 'True').lower() == 'true'
ALLOWED_HOSTS = [host.strip() for host in os.environ.get('DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1').split(',') if host.strip()]
render_host = os.environ.get('RENDER_EXTERNAL_HOSTNAME')
if render_host and render_host not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append(render_host)
if not DEBUG and (not os.environ.get('DJANGO_SECRET_KEY') or SECRET_KEY == 'django-insecure-dev-key-change-in-production'):
    raise ImproperlyConfigured('DJANGO_SECRET_KEY must be set when DJANGO_DEBUG is false.')

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    'rest_framework',
    'rest_framework_simplejwt',
    'rest_framework_simplejwt.token_blacklist',
    'corsheaders',
    'django_filters',
    'storages',

    'apps.users',
    'apps.products',
    'apps.categories',
    'apps.cart',
    'apps.orders',
    'apps.payments',
    'apps.delivery',
    'apps.reviews',
    'apps.dashboard',
    'apps.whatsapp',
    'apps.analytics',
]

MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',
    'config.cache_headers.ApiCacheControlMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'

DATABASES = {
    'default': {
        'ENGINE': os.environ.get('DB_ENGINE', 'django.db.backends.postgresql'),
        'NAME': os.environ.get('DB_NAME', 'bynzuri'),
        'USER': os.environ.get('DB_USER', 'bynzuri'),
        'PASSWORD': os.environ.get('DB_PASSWORD', 'bynzuri'),
        'HOST': os.environ.get('DB_HOST', 'localhost'),
        'PORT': os.environ.get('DB_PORT', '5432'),
    }
}

if os.environ.get('DATABASE_URL'):
    # The database is far from the web service, so opening a connection takes seconds: keep them.
    DATABASES['default'] = dj_database_url.config(
        conn_max_age=int(os.environ.get('DB_CONN_MAX_AGE', '3600')), conn_health_checks=True)
    if DATABASES['default']['ENGINE'] == 'django.db.backends.postgresql':
        # Notice a silently dropped idle connection quickly instead of hanging on it.
        DATABASES['default']['OPTIONS'] = {
            'connect_timeout': 10, 'keepalives_idle': 60, 'keepalives_interval': 10,
            'keepalives_count': 3, 'tcp_user_timeout': 30000,
            **DATABASES['default'].get('OPTIONS', {}),
        }

if os.environ.get('USE_SQLITE', '').lower() == 'true':
    DATABASES['default'] = {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }

CACHES = {
    # Holds request throttling counters; the default of 300 entries would evict active ones.
    'default': {
        'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
        'OPTIONS': {'MAX_ENTRIES': 10000},
    },
    # Separate from 'default' so catalogue entries never evict request throttling counters.
    'catalog': {
        'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
        'LOCATION': 'catalog',
        'OPTIONS': {'MAX_ENTRIES': 500},
    },
}

AUTH_USER_MODEL = 'users.User'

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Africa/Lusaka'
USE_I18N = True
USE_TZ = True

STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'static'

MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ),
    'DEFAULT_PERMISSION_CLASSES': (
        'rest_framework.permissions.AllowAny',
    ),
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 12,
    'DEFAULT_FILTER_BACKENDS': [
        'django_filters.rest_framework.DjangoFilterBackend',
        'rest_framework.filters.SearchFilter',
        'rest_framework.filters.OrderingFilter',
    ],
    'DEFAULT_THROTTLE_CLASSES': [
        'rest_framework.throttling.AnonRateThrottle',
        'rest_framework.throttling.UserRateThrottle',
    ],
    'DEFAULT_THROTTLE_RATES': {
        # Mobile networks put many customers behind one address, so browsing needs headroom.
        # Sensitive endpoints have their own limits below.
        'anon': '1000/hour',
        'auth': '100/hour',
        'login_account': '20/hour',
        'whatsapp_webhook': '100/hour',
        'user': '1000/hour',
        'email_verification': '30/hour',
        'password_reset': '15/hour',
        'support_inquiry': '10/hour',
        'analytics_events': '600/hour',
    },
}

SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=15),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=7),
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': True,
    'AUTH_HEADER_TYPES': ('Bearer',),
    'AUTH_TOKEN_CLASSES': ('rest_framework_simplejwt.tokens.AccessToken',),
}

CORS_ALLOWED_ORIGINS = os.environ.get(
    'CORS_ALLOWED_ORIGINS',
    'http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000,https://bynzuri.com,https://www.bynzuri.com'
).split(',')
CORS_ALLOWED_ORIGINS = [origin.strip() for origin in CORS_ALLOWED_ORIGINS if origin.strip()]
CORS_ALLOW_CREDENTIALS = True
_csrf_env_origins = [origin.strip() for origin in os.environ.get('CSRF_TRUSTED_ORIGINS', '').split(',') if origin.strip()]
CSRF_TRUSTED_ORIGINS = list(dict.fromkeys([
    *(origin for origin in CORS_ALLOWED_ORIGINS if origin.startswith(('http://', 'https://'))),
    *_csrf_env_origins,
]))

CELERY_BROKER_URL = os.environ.get('CELERY_BROKER_URL', 'redis://localhost:6379/0')
CELERY_RESULT_BACKEND = os.environ.get('CELERY_RESULT_BACKEND', 'redis://localhost:6379/0')
# Without a configured broker, queuing a task blocks the request while Celery retries.
WHATSAPP_NOTIFICATIONS_ENABLED = bool(os.environ.get('CELERY_BROKER_URL', '').strip())
CELERY_TASK_IGNORE_RESULT = True
CELERY_ACCEPT_CONTENT = ['json']
CELERY_TASK_SERIALIZER = 'json'
CELERY_BEAT_SCHEDULE = {
    'expire-unpaid-orders-hourly': {
        'task': 'apps.orders.tasks.expire_unpaid_orders',
        'schedule': 3600.0,
    },
    'refresh-analytics-models-daily': {
        'task': 'apps.analytics.tasks.refresh_analytics_models',
        'schedule': 86400.0,
    },
}

r2_keys = ('R2_ACCESS_KEY_ID', 'R2_SECRET_ACCESS_KEY', 'R2_BUCKET_NAME', 'R2_ENDPOINT_URL', 'R2_PUBLIC_DOMAIN')
r2_values = {key: os.environ.get(key, '').strip() for key in r2_keys}
if os.environ.get('REQUIRE_PERSISTENT_MEDIA', '').lower() == 'true' and not all(r2_values.values()):
    raise ImproperlyConfigured('Persistent media requires all R2 credentials, endpoint, bucket and public domain.')
if (r2_values['R2_ACCESS_KEY_ID'] or r2_values['R2_SECRET_ACCESS_KEY']) and not all(r2_values.values()):
    raise ImproperlyConfigured('R2 configuration is incomplete; provide all R2 settings or leave them unset.')

STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {'BACKEND': 'whitenoise.storage.CompressedManifestStaticFilesStorage'},
}
if all(r2_values.values()):
    STORAGES['default'] = {
        'BACKEND': 'storages.backends.s3.S3Storage',
        'OPTIONS': {
            'access_key': r2_values['R2_ACCESS_KEY_ID'],
            'secret_key': r2_values['R2_SECRET_ACCESS_KEY'],
            'bucket_name': r2_values['R2_BUCKET_NAME'],
            'endpoint_url': r2_values['R2_ENDPOINT_URL'],
            'custom_domain': r2_values['R2_PUBLIC_DOMAIN'],
            'region_name': 'auto',
            'default_acl': None,
            'querystring_auth': False,
            'file_overwrite': False,
            # Upload names are never reused, so the CDN and browsers may keep them for a year.
            'object_parameters': {'CacheControl': 'public, max-age=31536000, immutable'},
        },
    }

if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    SECURE_SSL_REDIRECT = True
    # Render probes the service over HTTP and treats redirects as healthy.
    SECURE_REDIRECT_EXEMPT = [r'^api/health/$']
    SECURE_HSTS_SECONDS = 31536000
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True

SECURE_REFERRER_POLICY = 'strict-origin-when-cross-origin'
SECURE_BROWSER_XSS_FILTER = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = 'DENY'
CSRF_COOKIE_HTTPONLY = True
CSRF_COOKIE_SAMESITE = 'Lax' if DEBUG else 'None'
SESSION_COOKIE_HTTPONLY = True

MICHOWAPI_API_KEY = os.environ.get('MICHOWAPI_API_KEY', '')
MICHOWAPI_WEBHOOK_SECRET = os.environ.get('MICHOWAPI_WEBHOOK_SECRET', '')
PAYMENT_WEBHOOK_SECRET = os.environ.get('PAYMENT_WEBHOOK_SECRET', '')
LENCO_API_KEY = os.environ.get('LENCO_API_KEY', '')
LENCO_API_BASE_URL = os.environ.get('LENCO_API_BASE_URL', 'https://api.lenco.co/access/v2')
LENCO_RELAY_URL = os.environ.get('LENCO_RELAY_URL', '')
LENCO_RELAY_SECRET = os.environ.get('LENCO_RELAY_SECRET', '')
# Secret: contains the proxy credentials. Sends Lenco requests from the proxy's fixed IP addresses.
LENCO_PROXY_URL = os.environ.get('LENCO_PROXY_URL', '').strip()


# Transactional email: configure only on the backend/worker, never in the browser.
RESEND_API_KEY = os.environ.get('RESEND_API_KEY', '').strip()
GOOGLE_CLIENT_ID = os.environ.get('GOOGLE_CLIENT_ID', '').strip()
PUBLIC_SITE_URL = os.environ.get('PUBLIC_SITE_URL', 'https://www.bynzuri.com').strip().rstrip('/')
RESEND_FROM_EMAIL = os.environ.get('RESEND_FROM_EMAIL', 'HairSkin by Nzuri <hairskincare@bynzuri.com>').strip()
RESEND_REPLY_TO = os.environ.get('RESEND_REPLY_TO', 'hairskincare@bynzuri.com').strip()
ORDER_NOTIFICATION_EMAIL = os.environ.get('ORDER_NOTIFICATION_EMAIL', 'hairskincare@bynzuri.com').strip()
SUPPORT_NOTIFICATION_EMAIL = os.environ.get('SUPPORT_NOTIFICATION_EMAIL', ORDER_NOTIFICATION_EMAIL).strip()
