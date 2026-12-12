from functools import wraps
import hashlib
import logging

from django.contrib.auth.views import LoginView, PasswordResetView
from django.core.cache import cache
from django.http import JsonResponse

security_logger = logging.getLogger('tracker.security')

LOGIN_MAX_ATTEMPTS = 5
LOGIN_LOCKOUT_SECONDS = 300


def get_client_ip(request) -> str:
    """Return remote client IP address without trusting spoofable headers."""
    return request.META.get('REMOTE_ADDR', '0.0.0.0') or '0.0.0.0'


def _login_cache_key(username: str, ip: str) -> str:
    raw = f'{username.strip().lower()}:{ip}'
    digest = hashlib.sha256(raw.encode('utf-8')).hexdigest()
    return f'auth_fail:{digest}'


def is_login_locked(username: str, ip: str) -> bool:
    if not username:
        return False
    attempts = cache.get(_login_cache_key(username, ip), 0)
    return attempts >= LOGIN_MAX_ATTEMPTS


def record_failed_login(username: str, ip: str) -> int:
    key = _login_cache_key(username or '<empty>', ip)
    if cache.add(key, 1, timeout=LOGIN_LOCKOUT_SECONDS):
        attempts = 1
    else:
        try:
            attempts = cache.incr(key)
        except ValueError:
            cache.set(key, 1, timeout=LOGIN_LOCKOUT_SECONDS)
            attempts = 1
    return attempts


def clear_failed_logins(username: str, ip: str) -> None:
    if username:
        cache.delete(_login_cache_key(username, ip))


def rate_limit(key_prefix: str, limit: int = 60, window: int = 60, json_response: bool = True):
    """Fixed-window rate limiter backed by Django's cache."""
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            ip = get_client_ip(request)
            actor = f'u{request.user.pk}' if request.user.is_authenticated else f'ip:{ip}'
            cache_key = f'rl:{key_prefix}:{actor}'
            if cache.add(cache_key, 1, timeout=window):
                count = 1
            else:
                try:
                    count = cache.incr(cache_key)
                except ValueError:
                    cache.set(cache_key, 1, timeout=window)
                    count = 1

            if count > limit:
                security_logger.warning(
                    'Rate limit exceeded prefix=%s actor=%s ip=%s path=%s',
                    key_prefix, actor, ip, request.path,
                )
                if json_response:
                    return JsonResponse(
                        {'error': 'Too many requests. Please slow down and try again shortly.'},
                        status=429,
                    )
                from django.http import HttpResponse
                return HttpResponse('Too many requests. Please try again shortly.', status=429)

            return view_func(request, *args, **kwargs)
        return _wrapped
    return decorator


class RateLimitedLoginView(LoginView):
    """LoginView that enforces brute-force lockout after repeated failed attempts."""

    def post(self, request, *args, **kwargs):
        username = (request.POST.get('username') or '').strip()
        ip = get_client_ip(request)
        if is_login_locked(username, ip):
            security_logger.warning(
                'Blocked locked-out login attempt username=%s ip=%s',
                username, ip,
            )
            form = self.get_form()
            form.add_error(
                None,
                'Too many failed login attempts. Your login is temporarily locked for 5 minutes.',
            )
            return self.render_to_response(self.get_context_data(form=form), status=429)
        return super().post(request, *args, **kwargs)


class RateLimitedPasswordResetView(PasswordResetView):
    """PasswordResetView throttled to prevent email flooding."""

    def post(self, request, *args, **kwargs):
        ip = get_client_ip(request)
        cache_key = f'rl:pwd_reset:{ip}'
        if not cache.add(cache_key, 1, timeout=300):
            try:
                count = cache.incr(cache_key)
            except ValueError:
                cache.set(cache_key, 1, timeout=300)
                count = 1
            if count > 5:
                security_logger.warning('Password reset rate limit exceeded ip=%s', ip)
                form = self.get_form()
                form.add_error(None, 'Too many password reset requests. Please wait a few minutes.')
                return self.render_to_response(self.get_context_data(form=form), status=429)
        return super().post(request, *args, **kwargs)


class AuthenticatedNoStoreMiddleware:
    """Prevent browser back-button caching of authenticated HTML pages after logout."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if (
            request.user.is_authenticated
            and not request.path.startswith('/static/')
            and request.path != '/sw.js'
            and 'text/html' in response.get('Content-Type', '')
        ):
            response['Cache-Control'] = 'no-store, no-cache, must-revalidate, private'
            response['Pragma'] = 'no-cache'
            response['Expires'] = '0'
        return response
