import pytest
from django.core.cache import caches


@pytest.fixture(autouse=True)
def clear_caches():
    """Request throttling counters and catalogue entries must not leak between tests."""
    for cache in caches.all(initialized_only=True):
        cache.clear()
