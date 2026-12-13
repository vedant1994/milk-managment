from django.urls import path

from . import api_views, export_views, views

urlpatterns = [
    path('', views.landing_view, name='home'),
    path('features/', views.features_view, name='features'),
    path('guides/', views.guides_list_view, name='guides'),
    path('guides/<slug:slug>/', views.guide_detail_view, name='guide_detail'),
    path('about/', views.about_view, name='about'),
    path('contact/', views.contact_view, name='contact'),
    path('privacy-policy/', views.privacy_view, name='privacy_policy'),
    path('terms/', views.terms_view, name='terms'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('settings/', views.settings_view, name='settings'),
    path('set-language/', views.set_language_view, name='set_language'),
    path('offline/', views.offline_view, name='offline'),
    path('accounts/register/', views.register_view, name='register'),
    path('accounts/revoke-sessions/', views.revoke_other_sessions_view, name='revoke_other_sessions'),

    # PWA root assets
    path('sw.js', views.service_worker_view, name='service_worker'),
    path('manifest.webmanifest', views.manifest_view, name='manifest'),
    path('ads.txt', views.ads_txt_view, name='ads_txt'),

    # Exports
    path('export/excel/', export_views.export_excel, name='export_excel'),
    path('export/pdf/', export_views.export_pdf, name='export_pdf'),

    # Offline Sync & Data JSON APIs
    path('api/health/', api_views.api_health, name='api_health'),
    path('api/entries/', api_views.api_entries, name='api_entries'),
    path('api/sync/', api_views.api_sync, name='api_sync'),
]
