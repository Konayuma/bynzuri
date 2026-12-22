"""HTTP caching rules for the API.

Public catalogue reads (products, categories, the sale banner) may be cached
briefly by browsers and shared caches. Everything else under /api/ — account,
cart, orders, payments, admin — is marked private and never stored, unless a
view chose its own Cache-Control.

Prices and stock in a cached catalogue response can be up to a few minutes
old (longer for changes made outside the web process, see catalog_cache). That is acceptable for browsing because the cart and order endpoints are
never cached and order creation re-checks stock and price under a row lock.
"""
from django.utils.cache import patch_cache_control, patch_vary_headers

PRIVATE_NO_STORE = 'private, no-store'

# Products: short lifetime so price, discount and stock changes show quickly.
CATALOG_CACHE = {'max_age': 60, 's_maxage': 60, 'stale_while_revalidate': 120}
# Categories change rarely.
CATEGORY_CACHE = {'max_age': 300, 's_maxage': 300, 'stale_while_revalidate': 3600}


def is_publicly_cacheable(request, response):
    return (
        request.method in ('GET', 'HEAD')
        and response.status_code == 200
        and 'HTTP_AUTHORIZATION' not in request.META
        and not response.cookies
    )


def apply_public_cache(request, response, max_age, s_maxage, stale_while_revalidate):
    if not is_publicly_cacheable(request, response):
        return response
    patch_cache_control(
        response,
        public=True,
        max_age=max_age,
        s_maxage=s_maxage,
        stale_while_revalidate=stale_while_revalidate,
    )
    # A shared cache must not hand an anonymous copy to a signed-in request.
    patch_vary_headers(response, ('Authorization',))
    return response


class PublicCacheMixin:
    """DRF view mixin: cache the listed actions publicly, everything else stays private."""

    public_cache_actions = ('list', 'retrieve')
    public_cache = CATALOG_CACHE

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        if getattr(self, 'action', None) in self.public_cache_actions:
            apply_public_cache(request, response, **self.public_cache)
        return response


class ApiCacheControlMiddleware:
    """Default every API response to private, no-store unless a view set its own policy."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if request.path.startswith('/api/') and not response.has_header('Cache-Control'):
            response['Cache-Control'] = PRIVATE_NO_STORE
        return response
