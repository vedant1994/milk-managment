from django.conf import settings
from django.contrib.auth.signals import user_logged_in, user_login_failed
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import UserMilkSettings
from .security import (
    clear_failed_logins,
    get_client_ip,
    record_failed_login,
    security_logger,
)


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def create_user_milk_settings(sender, instance, created, **kwargs):
    if created:
        UserMilkSettings.objects.get_or_create(user=instance)


@receiver(user_login_failed)
def on_user_login_failed(sender, credentials, request, **kwargs):
    username = (credentials or {}).get('username', '<unknown>')
    ip = get_client_ip(request) if request else '0.0.0.0'
    attempts = record_failed_login(username, ip)
    security_logger.warning(
        'Failed login attempt username=%s ip=%s attempts=%d',
        username, ip, attempts,
    )


@receiver(user_logged_in)
def on_user_logged_in(sender, request, user, **kwargs):
    ip = get_client_ip(request) if request else '0.0.0.0'
    clear_failed_logins(user.username, ip)
    security_logger.info('User logged in username=%s ip=%s', user.username, ip)
