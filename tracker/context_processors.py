from .i18n import SUPPORTED_LANGUAGES, TRANSLATIONS, get_translations, resolve_language

# Public content-rich routes eligible for AdSense (excludes app workspace, auth forms, offline, and legal pages)
ADSENSE_CONTENT_ROUTES = frozenset({'home', 'features', 'guides', 'guide_detail', 'about'})


def i18n_context(request):
    lang = resolve_language(request)
    url_name = getattr(getattr(request, 'resolver_match', None), 'url_name', '')
    user = getattr(request, 'user', None)
    display_name = (
        (user.first_name or user.username)
        if user and user.is_authenticated
        else ''
    )
    return {
        'lang': lang,
        'supported_languages': SUPPORTED_LANGUAGES,
        't': get_translations(lang),
        'all_translations': TRANSLATIONS,
        'show_adsense': url_name in ADSENSE_CONTENT_ROUTES,
        'display_name': display_name,
    }
