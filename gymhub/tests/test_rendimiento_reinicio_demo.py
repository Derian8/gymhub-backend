from time import perf_counter

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from users.demo import reiniciar_demo
from users.models import User


@pytest.mark.django_db
def test_reinicio_completo_limita_consultas(settings, admin_user):
    settings.DEMO_HABILITADO = True
    settings.DEMO_CORREO_ADMINISTRADOR = admin_user.email
    settings.DEMO_CORREOS_CLIENTES = ['principal@example.com']
    User.objects.create_user(username='principal', email='principal@example.com')
    reiniciar_demo()
    inicio = perf_counter()
    with CaptureQueriesContext(connection) as consultas:
        correos = reiniciar_demo()
    print(f'Reinicio: {len(consultas)} consultas, {perf_counter() - inicio:.3f}s')
    assert len(correos) == 100
    assert len(consultas) < 450
