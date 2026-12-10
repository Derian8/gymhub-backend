"""Entorno local de preparación, aislado de bases y servicios externos.

No se debe utilizar como configuración de despliegue ni para medir capacidad.
"""
from pathlib import Path
from django.core.exceptions import ImproperlyConfigured

if (Path(__file__).resolve().parent.parent / '.env').exists():
    raise ImproperlyConfigured('El piloto local no carga archivos .env; retíralo del directorio de backend antes de usar esta configuración.')

from .settings import *  # noqa: F401,F403

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / '.piloto_privado' / 'piloto.sqlite3',  # noqa: F405
    },
}
CACHES = {'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}}
STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
}
MEDIA_ROOT = BASE_DIR / '.piloto_privado' / 'media'  # noqa: F405
USE_S3_STORAGE = False
EMAIL_BACKEND = 'django.core.mail.backends.locmem.EmailBackend'
RESEND_HABILITADO = False
RESEND_API_KEY = ''
OPENROUTER_API_KEY = ''
GEMINI_API_KEY = ''
OPENAI_API_KEY = ''
AI_PROVIDER = 'deterministic'
CELERY_BROKER_URL = 'memory://'
CELERY_RESULT_BACKEND = 'cache+memory://'
CELERY_TASK_ALWAYS_EAGER = False
DEMO_HABILITADO = False
DEMO_CORREOS_CLIENTES = []
DEMO_CORREOS_DESTINATARIOS = []
DEMO_CORREO_ADMINISTRADOR = ''
SECRET_KEY = 'configuracion-local-aislada-no-desplegar'
