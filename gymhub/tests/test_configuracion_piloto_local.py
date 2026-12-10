import importlib


def test_entorno_piloto_local_no_utiliza_la_base_ni_servicios_configurados():
    ajustes = importlib.import_module('gymhub.settings_piloto_local')
    assert ajustes.DATABASES['default'] == {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': ajustes.BASE_DIR / '.piloto_privado' / 'piloto.sqlite3',
    }
    assert ajustes.STORAGES['default']['BACKEND'] == 'django.core.files.storage.FileSystemStorage'
    assert ajustes.MEDIA_ROOT == ajustes.BASE_DIR / '.piloto_privado' / 'media'
    assert ajustes.CACHES['default']['BACKEND'] == 'django.core.cache.backends.locmem.LocMemCache'
    assert ajustes.EMAIL_BACKEND == 'django.core.mail.backends.locmem.EmailBackend'
    assert not ajustes.RESEND_HABILITADO and not ajustes.RESEND_API_KEY
    assert not ajustes.OPENROUTER_API_KEY and not ajustes.GEMINI_API_KEY and not ajustes.OPENAI_API_KEY
    assert ajustes.AI_PROVIDER == 'deterministic'
    assert ajustes.CELERY_BROKER_URL == 'memory://'
    assert not ajustes.DEMO_HABILITADO
