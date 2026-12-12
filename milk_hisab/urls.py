from django.contrib import admin
from django.urls import include, path

from tracker.security import RateLimitedLoginView, RateLimitedPasswordResetView

urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/login/', RateLimitedLoginView.as_view(), name='login'),
    path('accounts/password_reset/', RateLimitedPasswordResetView.as_view(), name='password_reset'),
    path('accounts/', include('django.contrib.auth.urls')),
    path('', include('tracker.urls')),
]
