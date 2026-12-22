import hashlib

from rest_framework.throttling import AnonRateThrottle, SimpleRateThrottle


class AuthThrottle(AnonRateThrottle):
    """Per-address limit shared by the sign-in and sign-up endpoints, separate from browsing."""
    scope = 'auth'


class LoginAccountThrottle(SimpleRateThrottle):
    """Limit wrong passwords per account.

    Address limits can be dodged with a forged X-Forwarded-For header; this one
    cannot. Only failures count, so normal sign-ins never use it up.
    """
    scope = 'login_account'

    def get_cache_key(self, request, view):
        email = request.data.get('email') if hasattr(request.data, 'get') else None
        if not isinstance(email, str) or not email.strip():
            return None
        ident = hashlib.sha256(email.strip().lower().encode('utf-8', 'replace')).hexdigest()
        return self.cache_format % {'scope': self.scope, 'ident': ident}

    def throttle_success(self):
        # Allowed, but not counted: the view reports failures through record_failure.
        return True

    @classmethod
    def record_failure(cls, request, view):
        throttle = cls()
        if throttle.allow_request(request, view) and throttle.key:
            throttle.cache.set(throttle.key, [throttle.now, *throttle.history], throttle.duration)
