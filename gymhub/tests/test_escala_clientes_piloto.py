import pytest
from django.contrib.auth import get_user_model
from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIRequestFactory, force_authenticate

from users.models import ConfiguracionSistema
from users.views import MemberViewSet


@pytest.mark.django_db
def test_listado_con_300_clientes_conserva_consultas_acotadas(admin_user):
    """Mide consultas por página, no concurrencia ni capacidad de producción."""
    ConfiguracionSistema.principal()
    usuarios = get_user_model()
    for indice in range(300):
        usuarios.objects.create_user(
            username=f'escala_piloto_{indice}',
            email=f'escala_piloto_{indice}@example.invalid',
            role='member',
            requiere_cambio_contrasena=True,
        )

    vista = MemberViewSet.as_view({'get': 'list'})
    cantidades = []
    for tamano in (5, 20, 100):
        solicitud = APIRequestFactory().get(
            '/api/members/', {'ordering': 'riesgo_desc', 'page_size': tamano},
        )
        force_authenticate(solicitud, user=admin_user)
        with CaptureQueriesContext(connection) as consultas:
            respuesta = vista(solicitud)
            respuesta.render()
        assert respuesta.status_code == 200
        assert len(respuesta.data['results']) == tamano
        assert respuesta.data['count'] >= 300
        cantidades.append(len(consultas))
    assert len(set(cantidades)) == 1
    assert cantidades[-1] <= 3
