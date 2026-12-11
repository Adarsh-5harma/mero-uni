"""Small cache-based fixed-window rate limiter for the public AI endpoints."""
from django.core.cache import cache


def client_key(request, scope):
    """Identify a client by address; swap in a user id if you ever add auth."""
    return f'{scope}:{request.META.get("REMOTE_ADDR", "unknown")}'


def is_rate_limited(key, limit, window_seconds):
    """Count hits for ``key`` and return True once ``limit`` is exceeded.

    Works across workers when a shared cache (Redis/Memcached) is
    configured, and per process with the default local-memory cache.
    """
    cache_key = f'rate-limit:{key}'
    if cache.add(cache_key, 1, window_seconds):
        return False
    try:
        count = cache.incr(cache_key)
    except ValueError:
        # Key expired between add and incr - start a fresh window.
        cache.set(cache_key, 1, window_seconds)
        return False
    return count > limit
