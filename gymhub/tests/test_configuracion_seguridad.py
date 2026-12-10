import pytest
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from users.models import ConfiguracionSistema, requiere_cambio_contrasena_efectivo


@pytest.mark.django_db
def test_reinicio_simulacro_deshabilitado_incluso_si_demo_esta_activo(admin_client, settings, mocker):
    settings.DEMO_HABILITADO = True
    reinicio = mocker.patch('users.demo.reiniciar_demo')
    respuesta = admin_client.post('/api/admin/demo/', {'confirmado': True}, format='json')
    assert respuesta.status_code == 403
    reinicio.assert_not_called()


@pytest.mark.django_db
def test_configuracion_exige_cambio_por_defecto(member_user):
    member_user.requiere_cambio_contrasena = True
    member_user.save(update_fields=['requiere_cambio_contrasena'])

    assert ConfiguracionSistema.principal().exigir_cambio_contrasena_cliente is True
    assert requiere_cambio_contrasena_efectivo(member_user) is True


@pytest.mark.django_db
def test_configuracion_demo_no_desactiva_cambio_pendiente(member_user, trainer_user):
    ConfiguracionSistema.principal().exigir_cambio_contrasena_cliente = False
    ConfiguracionSistema.principal().save(update_fields=['exigir_cambio_contrasena_cliente', 'actualizado_en'])
    member_user.requiere_cambio_contrasena = True
    member_user.save(update_fields=['requiere_cambio_contrasena'])
    trainer_user.requiere_cambio_contrasena = True
    trainer_user.save(update_fields=['requiere_cambio_contrasena'])

    assert requiere_cambio_contrasena_efectivo(member_user) is True
    assert requiere_cambio_contrasena_efectivo(trainer_user) is True


@pytest.mark.django_db
def test_cliente_debe_cambiar_clave_antes_de_acceder(member_user):
    configuracion = ConfiguracionSistema.principal()
    configuracion.exigir_cambio_contrasena_cliente = False
    configuracion.save()
    member_user.set_password('TemporalSegura123!')
    member_user.requiere_cambio_contrasena = True
    member_user.save()
    cliente = APIClient()
    token = RefreshToken.for_user(member_user).access_token
    cliente.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')

    assert cliente.get('/auth/me/').data['requiere_cambio_contrasena'] is True
    assert cliente.get('/api/members/').status_code == 401
    respuesta = cliente.post('/auth/change-password/', {
        'contrasena_actual': 'TemporalSegura123!',
        'contrasena_nueva': 'NuevaClaveSegura789!',
    }, format='json')
    assert respuesta.status_code == 200
    member_user.refresh_from_db()
    assert member_user.check_password('NuevaClaveSegura789!')
    assert member_user.requiere_cambio_contrasena is False
    assert cliente.get('/auth/me/').data['requiere_cambio_contrasena'] is False
