from datetime import timedelta
from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone
from freezegun import freeze_time
from rest_framework.test import APIClient

from attendance.models import Attendance, IngresoPendienteQr
from billing.models import MemberSubscription
from billing.services import initialize_subscription


@pytest.fixture
def escenario(member_profile, member_client, membership_plan):
    entrenador = get_user_model().objects.create_user(
        username='entrenador_ingreso', email='entrenador_ingreso@example.invalid', role='trainer',
    )
    recepcion = APIClient()
    recepcion.force_authenticate(entrenador)
    member_client.force_authenticate(member_profile.user)
    hoy = timezone.localdate()
    membresia = MemberSubscription.objects.create(
        member=member_profile, trainer=entrenador, plan=membership_plan,
        membership_name='Prueba', agreed_price='12000', start_date=hoy - timedelta(days=35),
        next_billing_date=hoy - timedelta(days=35), recurrence_type='monthly',
        grace_period_days=0, status='pending',
    )
    _, cobro = initialize_subscription(membresia)
    qr = member_client.get('/api/attendance/qr-token/').data['token']
    return recepcion, member_client, member_profile, entrenador, cobro, qr


def escanear(recepcion, qr):
    return recepcion.post('/api/attendance/check-in/', {'qr_token': qr}, format='json')


def pagar(recepcion, cobro, **datos):
    with patch('billing.correos.encolar_comprobante'):
        return recepcion.post(f'/api/payment-records/{cobro.pk}/mark-paid/', {'method': 'cash', **datos}, format='json')


@pytest.mark.django_db
def test_pago_con_escaneo_reciente_registra_asistencia_sin_duplicar(escenario):
    recepcion, cliente, perfil, entrenador, cobro, qr = escenario
    assert escanear(recepcion, qr).status_code == 403
    assert escanear(recepcion, qr).status_code == 403
    assert IngresoPendienteQr.objects.filter(cliente=perfil).count() == 1
    resultado = pagar(recepcion, cobro)
    assert resultado.status_code == 200, resultado.data
    assert resultado.data['asistencia_automatica']['estado'] == 'registrada'
    asistencia = Attendance.objects.get(member=perfil)
    assert asistencia.checked_in_by == entrenador
    assert resultado.data['asistencia_automatica']['asistencia_id'] == asistencia.pk
    assert cliente.get('/api/entrenamiento-cliente/').data['acceso_habilitado'] is True
    assert not IngresoPendienteQr.objects.filter(cliente=perfil).exists()
    assert pagar(recepcion, cobro).status_code == 400
    assert Attendance.objects.filter(member=perfil).count() == 1


@pytest.mark.django_db
def test_pago_sin_escaneo_no_inventa_asistencia(escenario):
    recepcion, cliente, perfil, _, cobro, _ = escenario
    resultado = pagar(recepcion, cobro)
    assert resultado.status_code == 200
    assert resultado.data['asistencia_automatica']['estado'] == 'sin_ingreso_pendiente'
    assert not Attendance.objects.filter(member=perfil).exists()
    assert cliente.get('/api/entrenamiento-cliente/').data['motivo'] == 'asistencia_requerida'


@pytest.mark.django_db
def test_escaneo_de_cliente_desactivado_no_genera_ingreso(escenario):
    recepcion, _, perfil, _, _, qr = escenario
    perfil.is_active = False
    perfil.save(update_fields=['is_active'])
    resultado = escanear(recepcion, qr)
    assert resultado.status_code == 403
    assert resultado.data['reason'] == 'member_inactive'
    assert not IngresoPendienteQr.objects.filter(cliente=perfil).exists()


@pytest.mark.django_db
def test_atraso_mayor_a_30_dias_registra_ingreso_si_el_perfil_sigue_activo(escenario):
    recepcion, cliente, perfil, _, cobro, qr = escenario
    membresia = cobro.schedule.subscription
    membresia.current_period_end = timezone.localdate() - timedelta(days=31)
    membresia.status = 'expired'
    membresia.save(update_fields=['current_period_end', 'status'])
    bloqueo = escanear(recepcion, qr)
    assert bloqueo.status_code == 403
    assert bloqueo.data['reason'] == 'member_inactive'
    assert IngresoPendienteQr.objects.filter(cliente=perfil).exists()
    resultado = pagar(recepcion, cobro)
    assert resultado.status_code == 200, resultado.data
    assert resultado.data['asistencia_automatica']['estado'] == 'registrada'
    assert cliente.get('/api/entrenamiento-cliente/').data['acceso_habilitado'] is True


@pytest.mark.django_db
def test_pago_tras_vencer_plazo_exige_nuevo_qr(escenario):
    recepcion, cliente, perfil, _, cobro, qr = escenario
    momento = timezone.now()
    with freeze_time(momento):
        assert escanear(recepcion, qr).status_code == 403
    with freeze_time(momento + timedelta(minutes=16)):
        resultado = pagar(recepcion, cobro)
        assert resultado.status_code == 200
        assert resultado.data['asistencia_automatica']['estado'] == 'ingreso_vencido'
        assert not Attendance.objects.filter(member=perfil).exists()
        assert cliente.get('/api/entrenamiento-cliente/').data['acceso_habilitado'] is False
        assert escanear(recepcion, qr).status_code == 201
        assert cliente.get('/api/entrenamiento-cliente/').data['acceso_habilitado'] is True


@pytest.mark.django_db
def test_pagar_deuda_sola_no_registra_asistencia(escenario):
    recepcion, _, perfil, _, cobro, qr = escenario
    assert escanear(recepcion, qr).status_code == 403
    resultado = pagar(recepcion, cobro, aplicacion='deuda')
    assert resultado.status_code == 200
    assert resultado.data['asistencia_automatica'] is None
    assert not Attendance.objects.filter(member=perfil).exists()


@pytest.mark.django_db
@pytest.mark.parametrize(('salida', 'estado'), [(False, 'existente'), (True, 'salida_registrada')])
def test_pago_respeta_asistencia_existente_y_salida(escenario, salida, estado):
    recepcion, cliente, perfil, _, cobro, qr = escenario
    asistencia = Attendance.objects.create(member=perfil, check_out_time=timezone.now() if salida else None)
    assert escanear(recepcion, qr).status_code == 403
    resultado = pagar(recepcion, cobro)
    assert resultado.status_code == 200
    assert resultado.data['asistencia_automatica'] == {'estado': estado, 'asistencia_id': asistencia.pk}
    assert Attendance.objects.filter(member=perfil).count() == 1
    assert cliente.get('/api/entrenamiento-cliente/').data['acceso_habilitado'] is (not salida)


@pytest.mark.django_db
def test_fallo_de_asistencia_revierte_el_pago_y_conserva_escaneo(escenario):
    recepcion, _, perfil, _, cobro, qr = escenario
    assert escanear(recepcion, qr).status_code == 403
    with patch('attendance.ingreso_pendiente.Attendance.objects.create', side_effect=RuntimeError('fallo de prueba')):
        with pytest.raises(RuntimeError, match='fallo de prueba'):
            pagar(recepcion, cobro)
    cobro.refresh_from_db()
    assert cobro.status != 'paid'
    assert IngresoPendienteQr.objects.filter(cliente=perfil).exists()
    assert not Attendance.objects.filter(member=perfil).exists()
