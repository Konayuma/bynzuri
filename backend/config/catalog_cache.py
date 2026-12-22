"""In-process cache for public catalogue reads, so most browsing never touches the database.

Entries last a few minutes and are dropped as soon as this process changes a
product, discount, category or delivery option. Changes made elsewhere (a cron
job, a shell, another worker process) show up when the entry expires. Carts and
checkout never read from here.
"""
import hashlib
import uuid
from functools import wraps

from django.core.cache import caches
from django.db import transaction
from django.utils import timezone
from rest_framework.response import Response

CATALOG_TTL = 300
_VERSION_KEY = 'version'


def _cache():
    return caches['catalog']


def _bump_version():
    _cache().set(_VERSION_KEY, uuid.uuid4().hex, None)


def invalidate_catalog_cache(**kwargs):
    """Drop every entry. Also usable directly as a model signal receiver."""
    _bump_version()
    # A read that ran before this transaction commits may have cached the old rows again.
    if transaction.get_connection().in_atomic_block:
        transaction.on_commit(_bump_version)


def cached_payload(key, build):
    """Return build()'s value, reusing a recent one stored under the same key."""
    cache = _cache()
    # Read the version before building, so data read before a change is never
    # stored where requests made after the change would find it.
    version = cache.get(_VERSION_KEY)
    if version is None:
        version = uuid.uuid4().hex
        cache.set(_VERSION_KEY, version, None)
    # Sales start and end at midnight, so yesterday's prices must not carry over.
    full_key = hashlib.sha256(f'{version}:{timezone.localdate()}:{key}'.encode()).hexdigest()
    hit = cache.get(full_key)
    if hit is not None:
        return hit[0]
    value = build()
    cache.set(full_key, (value,), CATALOG_TTL)
    return value


def cached_view(method):
    """Cache the data of a view method whose output is the same for every visitor."""
    @wraps(method)
    def wrapper(self, request, *args, **kwargs):
        # Errors are raised as exceptions, so only successful data is stored.
        return Response(cached_payload(
            request.build_absolute_uri(),
            lambda: method(self, request, *args, **kwargs).data,
        ))
    return wrapper


class CachedReadMixin:
    """Cache list and retrieve on a viewset that returns the same data to everyone."""

    @cached_view
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    @cached_view
    def retrieve(self, request, *args, **kwargs):
        return super().retrieve(request, *args, **kwargs)
