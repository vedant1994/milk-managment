from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.sessions.models import Session
from django.db import IntegrityError
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.template.loader import render_to_string
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from .forms import RegisterForm, UserMilkSettingsForm
from .guides_data import ARTICLES, ARTICLES_BY_SLUG
from .i18n import VALID_LANG_CODES
from .models import MilkSession, MilkType
from .security import get_client_ip, security_logger
from .services import get_period_summary, get_user_settings


def landing_view(request):
    """Public landing page explaining all features; redirects signed-in users to dashboard."""
    if request.user.is_authenticated:
        return redirect('dashboard')
    return render(request, 'tracker/landing.html', {'featured_articles': ARTICLES[:3]})


@require_GET
def features_view(request):
    return render(request, 'tracker/features.html')


@require_GET
def about_view(request):
    return render(request, 'tracker/about.html')


@require_GET
def guides_list_view(request):
    return render(request, 'tracker/guides.html', {'articles': ARTICLES})


@require_GET
def guide_detail_view(request, slug):
    article = ARTICLES_BY_SLUG.get(slug)
    if not article:
        raise Http404('Guide not found')
    related = [a for a in ARTICLES if a['slug'] != slug][:3]
    return render(request, 'tracker/guide_detail.html', {'article': article, 'related_articles': related})


@require_GET
def contact_view(request):
    return render(request, 'tracker/contact.html')


@require_GET
def privacy_view(request):
    return render(request, 'tracker/privacy.html')


@require_GET
def terms_view(request):
    return render(request, 'tracker/terms.html')


@require_GET
def ads_txt_view(request):
    """Serve Google AdSense publisher authorization at /ads.txt."""
    return HttpResponse(
        'google.com, pub-6532475472595741, DIRECT, f08c47fec0942fa0\n',
        content_type='text/plain; charset=utf-8',
    )


@login_required
def dashboard(request):
    """Main daily milk usage & spending dashboard (also cached as PWA app shell)."""
    today = timezone.localdate()
    month_param = request.GET.get('month', today.strftime('%Y-%m'))
    user_settings = get_user_settings(request.user)
    summary = get_period_summary(request.user, month_str=month_param)

    context = {
        'user_settings': user_settings,
        'summary': summary,
        'selected_month': month_param,
        'today_iso': today.isoformat(),
        'milk_types': MilkType.choices,
        'milk_sessions': MilkSession.choices,
    }
    return render(request, 'tracker/dashboard.html', context)


@login_required
def settings_view(request):
    """Manage default milk rate, quantity, currency, budget, and dairy vendor WhatsApp."""
    user_settings = get_user_settings(request.user)
    if request.method == 'POST':
        form = UserMilkSettingsForm(request.POST, instance=user_settings)
        if form.is_valid():
            form.save()
            messages.success(request, 'Milk preferences saved successfully.')
            return redirect('settings')
    else:
        form = UserMilkSettingsForm(instance=user_settings)

    return render(request, 'tracker/settings.html', {
        'form': form,
        'user_settings': user_settings,
    })


def register_view(request):
    """User registration view with automatic login."""
    if request.user.is_authenticated:
        return redirect('dashboard')

    if request.method == 'POST':
        form = RegisterForm(request.POST)
        if form.is_valid():
            try:
                user = form.save()
            except IntegrityError:
                form.add_error(
                    'username',
                    'An account with this username or email already exists. Please log in or choose another.',
                )
            else:
                login(request, user)
                messages.success(request, f'Welcome to Milk Hisab, {user.first_name or user.username}!')
                return redirect('dashboard')
    else:
        form = RegisterForm()

    return render(request, 'registration/register.html', {'form': form})


@require_GET
def offline_view(request):
    """Offline fallback page served by the Service Worker when uncached."""
    return render(request, 'tracker/offline.html')


@require_GET
@never_cache
def service_worker_view(request):
    """Serve sw.js from root '/' so the Service Worker has full-origin scope."""
    js_content = render_to_string('tracker/sw.js')
    response = HttpResponse(js_content, content_type='application/javascript; charset=utf-8')
    response['Service-Worker-Allowed'] = '/'
    return response


@require_GET
def manifest_view(request):
    """Serve the Web App Manifest from root '/manifest.webmanifest'."""
    manifest_json = render_to_string('tracker/manifest.webmanifest')
    return HttpResponse(manifest_json, content_type='application/manifest+json; charset=utf-8')


@login_required
@require_POST
def revoke_other_sessions_view(request):
    """Revoke all other active device sessions for the authenticated user."""
    current_key = request.session.session_key
    revoked_count = 0
    for session in Session.objects.filter(expire_date__gte=timezone.now()):
        if session.session_key == current_key:
            continue
        data = session.get_decoded()
        if str(data.get('_auth_user_id')) == str(request.user.pk):
            session.delete()
            revoked_count += 1

    security_logger.info(
        'User revoked other sessions username=%s count=%d ip=%s',
        request.user.username, revoked_count, get_client_ip(request),
    )
    messages.success(
        request,
        f'Signed out {revoked_count} other active device session(s).' if revoked_count else 'No other active sessions found.',
    )
    return redirect('settings')


def set_language_view(request):
    """Switch active UI language between English, Gujarati, and Hindi."""
    lang_code = (
        request.POST.get('lang')
        or request.GET.get('lang')
        or 'en'
    ).strip().lower()
    if lang_code not in VALID_LANG_CODES:
        lang_code = 'en'

    request.session['app_lang'] = lang_code

    next_url = request.POST.get('next') or request.GET.get('next') or request.META.get('HTTP_REFERER') or '/'
    if not url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        next_url = '/'

    response = redirect(next_url)
    response.set_cookie(
        'milk_hisab_lang',
        lang_code,
        max_age=60 * 60 * 24 * 365,
        samesite='Lax',
        secure=request.is_secure(),
    )
    return response
