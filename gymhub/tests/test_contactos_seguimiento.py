from datetime import timedelta
from unittest.mock import patch

import pytest
from django.utils import timezone

from attendance.models import Attendance


@pytest.mark.django_db
def test_contactos_reales_solo_administracion(admin_client, member_client, api_client, member_profile):
    member_profile.phone = '88887777'
    member_profile.join_date = timezone.localdate() - timedelta(days=60)
    member_profile.save()
    ruta = '/api/ai-chat/contactos-seguimiento/'
    with patch('ai_chat.agentes_administracion.consultar_copilot') as proveedor:
        respuesta = admin_client.get(ruta)
    proveedor.assert_not_called()
    assert respuesta.status_code == 200
    assert respuesta.data['clientes'][0]['correo'] == member_profile.user.email
    assert respuesta.data['clientes'][0]['telefono'] == '88887777'
    assert respuesta.data['clientes'][0]['dias_sin_asistir'] == 60
    assert member_client.get(ruta).status_code == 403
    assert api_client.get(ruta).status_code in (401, 403)


@pytest.mark.django_db
def test_ultima_asistencia_y_cuentas_activas(admin_client, member_profile):
    ruta = '/api/ai-chat/contactos-seguimiento/'
    Attendance.objects.create(member=member_profile, check_in_time=timezone.now() - timedelta(days=45), attendance_date=timezone.localdate() - timedelta(days=45))
    assert len(admin_client.get(ruta).data['clientes']) == 1
    reciente = Attendance.objects.create(member=member_profile)
    assert admin_client.get(ruta).data['clientes'] == []
    reciente.delete()
    member_profile.user.is_active = False
    member_profile.user.save()
    assert admin_client.get(ruta).data['clientes'] == []


@pytest.mark.django_db
def test_no_invita_a_nuevos_ni_dados_de_baja(admin_client, member_profile):
    ruta = '/api/ai-chat/contactos-seguimiento/'
    assert admin_client.get(ruta).data['clientes'] == []
    member_profile.join_date = timezone.localdate() - timedelta(days=31)
    member_profile.is_active = False
    member_profile.save()
    assert admin_client.get(ruta).data['clientes'] == []


@pytest.mark.django_db
def test_identifica_correos_ficticios_del_catalogo_antiguo(admin_client, member_profile):
    member_profile.join_date = timezone.localdate() - timedelta(days=45)
    member_profile.save()
    member_profile.user.email = 'cliente.demo01@gymhub.com'
    member_profile.user.save()
    respuesta = admin_client.get('/api/ai-chat/contactos-seguimiento/')
    assert respuesta.data['clientes'][0]['es_demostracion'] is True
