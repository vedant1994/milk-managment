from .i18n import SUPPORTED_LANGUAGES, TRANSLATIONS, get_translations, resolve_language


def i18n_context(request):
    lang = resolve_language(request)
    return {
        'lang': lang,
        'supported_languages': SUPPORTED_LANGUAGES,
        't': get_translations(lang),
        'all_translations': TRANSLATIONS,
    }
