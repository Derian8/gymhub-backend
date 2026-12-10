from datetime import timedelta
from unittest.mock import patch

import pytest
from django.utils import timezone
from freezegun import freeze_time

from attendance.acceso_entrenamiento import estado_acceso_entrenamiento
from attendance.models import Attendance, PermisoEntrenamientoPago
from billing.models import MemberSubscription
from billing.services import create_pending_charge, mark_payment_paid

pytestmark = pytest.mark.django_db
URL = '/api/entrenamiento-cliente/'


@pytest.fixture
def membresia(member_profile, membership_plan, training_plan, member_client):
    member_client.force_authenticate(member_profile.user)
    training_plan.status = 'active'
    training_plan.save()
    hoy = timezone.localdate()
    return MemberSubscription.objects.create(
        member=member_profile, plan=membership_plan,
        trainer=member_profile.trainer_asignado, membership_name=membership_plan.name,
        agreed_price=membership_plan.price, start_date=hoy - timedelta(days=31),
        current_period_start=hoy - timedelta(days=31), current_period_end=hoy + timedelta(days=10),
        next_billing_date=hoy + timedelta(days=11), status='active', is_active=True,
    )


def vencer(membresia):
    membresia.current_period_end = timezone.localdate() - timedelta(days=1)
    membresia.status = 'expired'
    membresia.save()
    return create_pending_charge(membresia, timezone.localdate())[1]


def iniciar(cliente, plan):
    return cliente.post(URL, {'workout_day_id': plan.workout_days.first().pk}, format='json')


def test_al_dia_sin_asistencia_no_habilita_ni_por_url_directa(membresia, member_client, training_plan):
    assert member_client.get(URL).data['acceso_habilitado'] is False
    assert member_client.get(URL).data['motivo'] == 'asistencia_requerida'
    assert iniciar(member_client, training_plan).status_code == 403
    assert member_client.post('/api/workout-sessions/', {'workout_day_id': training_plan.workout_days.first().pk}).status_code == 403
    assert member_client.post('/api/member/ver-rutina/').status_code == 403


def test_al_dia_con_asistencia_habilita(membresia, member_client, member_profile, training_plan):
    asistencia = Attendance.objects.create(member=member_profile)
    assert member_client.get(URL).data['acceso_habilitado'] is True
    respuesta = iniciar(member_client, training_plan)
    assert respuesta.status_code == 201
    assert respuesta.data['attendance'] == asistencia.pk


def test_pendiente_bloquea_incluso_con_asistencia(membresia, member_client, member_profile, training_plan):
    vencer(membresia)
    Attendance.objects.create(member=member_profile, es_excepcion_comercial=True)
    assert member_client.get(URL).data['acceso_habilitado'] is False
    assert iniciar(member_client, training_plan).status_code == 403


def test_pago_que_regulariza_habilita_sin_otra_asistencia(membresia, member_client, member_profile, training_plan):
    cobro = vencer(membresia)
    assert iniciar(member_client, training_plan).status_code == 403
    mark_payment_paid(cobro, enviar_comprobante=False)
    assert PermisoEntrenamientoPago.objects.filter(cliente=member_profile, pago=cobro).count() == 1
    assert not Attendance.objects.filter(member=member_profile).exists()
    assert member_client.get(URL).data['acceso_habilitado'] is True
    assert member_client.post('/api/member/ver-rutina/').status_code == 200
    respuesta = iniciar(member_client, training_plan)
    assert respuesta.status_code == 201
    assert respuesta.data['attendance'] is None
    mark_payment_paid(cobro, enviar_comprobante=False)
    assert PermisoEntrenamientoPago.objects.filter(pago=cobro).count() == 1


def test_pago_deuda_no_habilita(membresia, member_client, training_plan):
    cobro = vencer(membresia)
    mark_payment_paid(cobro, aplicacion='deuda', enviar_comprobante=False)
    assert not PermisoEntrenamientoPago.objects.exists()
    assert iniciar(member_client, training_plan).status_code == 403


def test_pago_anticipado_no_sustituye_asistencia(membresia, member_client, training_plan):
    cobro = create_pending_charge(membresia, timezone.localdate())[1]
    mark_payment_paid(cobro, enviar_comprobante=False)
    assert not PermisoEntrenamientoPago.objects.exists()
    assert iniciar(member_client, training_plan).status_code == 403


@freeze_time('2026-11-26 23:00:00+00:00')
def test_permiso_pago_solo_dia_actual_costa_rica(membresia, member_profile):
    cobro = vencer(membresia)
    mark_payment_paid(cobro, enviar_comprobante=False)
    assert estado_acceso_entrenamiento(member_profile)['habilitado'] is True
    with freeze_time('2026-11-27 05:59:59+00:00'):
        assert estado_acceso_entrenamiento(member_profile)['habilitado'] is True
    with freeze_time('2026-11-27 06:00:00+00:00'):
        assert estado_acceso_entrenamiento(member_profile)['habilitado'] is False


def test_fallo_revierte_pago_y_permiso_juntos(membresia):
    cobro = vencer(membresia)
    with patch('attendance.models.PermisoEntrenamientoPago.objects.get_or_create', side_effect=RuntimeError('prueba')):
        with pytest.raises(RuntimeError):
            mark_payment_paid(cobro, enviar_comprobante=False)
    cobro.refresh_from_db()
    assert cobro.status == 'pending'
    assert not PermisoEntrenamientoPago.objects.exists()
