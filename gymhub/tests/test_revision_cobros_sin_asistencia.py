from datetime import timedelta

import pytest
from django.utils import timezone

from attendance.models import Attendance
from billing.models import PaymentRecord, PaymentSchedule
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.auth import get_user_model


@pytest.mark.django_db
def test_revision_y_anulacion_explicita(admin_client, member_client, member_profile, admin_user):
    hoy = timezone.localdate()
    calendario = PaymentSchedule.objects.create(
        member=member_profile, due_date=hoy - timedelta(days=60),
        period_start=hoy - timedelta(days=60), period_end=hoy - timedelta(days=30),
    )
    cobro = PaymentRecord.objects.create(schedule=calendario, amount=1000, status='late')
    url = f'/api/payment-records/{cobro.id}/'
    assert admin_client.get(url).data['revision_sin_asistencias'] is True
    assert member_client.post(url + 'anular-sin-asistencias/', {'motivo': 'Sin visitas'}).status_code == 403
    assert admin_client.post(url + 'anular-sin-asistencias/', {}).status_code == 400
    assert admin_client.post(url + 'anular-sin-asistencias/', {'motivo': None}, format='json').status_code == 400
    cobro.refresh_from_db()
    assert cobro.status == 'late'
    assert admin_client.post(url + 'anular-sin-asistencias/', {'motivo': 'Confirmado con el cliente'}).status_code == 200
    cobro.refresh_from_db()
    calendario.refresh_from_db()
    assert cobro.status == 'void'
    assert not calendario.is_active
    assert admin_user.audit_logs.filter(action_type='cobro_anulado_sin_asistencias', target_id=str(cobro.id)).exists()
    assert admin_client.post(url + 'mark-paid/').status_code in (400, 404)


@pytest.mark.django_db
def test_periodos_con_asistencia_o_incompletos_no_son_anulables(admin_client, member_profile):
    hoy = timezone.localdate()
    calendario = PaymentSchedule.objects.create(
        member=member_profile, due_date=hoy - timedelta(days=60),
        period_start=hoy - timedelta(days=60), period_end=hoy - timedelta(days=30),
    )
    cobro = PaymentRecord.objects.create(schedule=calendario, amount=1000, status='pending')
    Attendance.objects.create(member=member_profile, attendance_date=hoy - timedelta(days=40))
    url = f'/api/payment-records/{cobro.id}/'
    assert admin_client.get(url).data['revision_sin_asistencias'] is False
    assert admin_client.post(url + 'anular-sin-asistencias/', {'motivo': 'Prueba'}).status_code == 400
    calendario.period_end = None
    calendario.save(update_fields=['period_end'])
    assert admin_client.get(url).data['revision_sin_asistencias'] is False
    assert admin_client.post(url + 'anular-sin-asistencias/', {'motivo': 'Prueba'}).status_code == 400


@pytest.mark.django_db
def test_solicitud_requiere_revision_y_decision_del_dueno(admin_client, member_profile):
    from billing.models import SolicitudAnulacionCobro

    hoy = timezone.localdate()
    calendario = PaymentSchedule.objects.create(member=member_profile, due_date=hoy - timedelta(days=60),
        period_start=hoy - timedelta(days=60), period_end=hoy - timedelta(days=30))
    cobro = PaymentRecord.objects.create(schedule=calendario, amount=1000, status='late')
    entrenador = get_user_model().objects.create_user(username='solicitante', email='solicitante@example.invalid', password='Prueba123!', role='trainer')
    cliente = APIClient()
    cliente.credentials(HTTP_AUTHORIZATION=f'Bearer {RefreshToken.for_user(entrenador).access_token}')
    ruta = f'/api/payment-records/{cobro.id}/solicitar-anulacion/'
    respuesta = cliente.post(ruta, {'motivo': 'Confirmar ausencia'}, format='json')
    assert respuesta.status_code == 201
    assert cliente.post(ruta, {'motivo': 'Repetida'}, format='json').status_code == 400
    cobro.refresh_from_db()
    assert cobro.status == 'late'
    solicitud = SolicitudAnulacionCobro.objects.get(pk=respuesta.data['id'])
    assert admin_client.get('/api/admin/solicitudes-anulacion/').data['results'][0]['id'] == solicitud.id
    resolver = f'/api/admin/solicitudes-anulacion/{solicitud.id}/resolver/'
    assert cliente.post(resolver, {'decision': 'aprobar', 'motivo': 'Confirmado'}, format='json').status_code == 401
    assert admin_client.post(resolver, {'decision': 'aprobar', 'motivo': 'Confirmado'}, format='json').status_code == 200
    cobro.refresh_from_db()
    solicitud.refresh_from_db()
    assert cobro.status == 'void'
    assert solicitud.estado == 'aprobada'
    assert admin_client.post(resolver, {'decision': 'aprobar', 'motivo': 'Repetida'}, format='json').status_code == 400


@pytest.mark.django_db
def test_solicitud_no_anula_si_el_cobro_ya_fue_pagado(admin_client, member_profile):
    from billing.models import SolicitudAnulacionCobro
    hoy = timezone.localdate()
    calendario = PaymentSchedule.objects.create(member=member_profile, due_date=hoy - timedelta(days=60),
        period_start=hoy - timedelta(days=60), period_end=hoy - timedelta(days=30))
    cobro = PaymentRecord.objects.create(schedule=calendario, amount=1000, status='paid')
    solicitante = get_user_model().objects.create_user(username='solicitante2', email='solicitante2@example.invalid', password='Prueba123!', role='trainer')
    solicitud = SolicitudAnulacionCobro.objects.create(cobro=cobro, solicitante=solicitante, motivo='Revisar')
    ruta = f'/api/admin/solicitudes-anulacion/{solicitud.id}/resolver/'
    assert admin_client.post(ruta, {'decision': 'aprobar', 'motivo': 'Confirmado'}, format='json').status_code == 400
    cobro.refresh_from_db()
    solicitud.refresh_from_db()
    assert cobro.status == 'paid'
    assert solicitud.estado == 'pendiente'
    assert admin_client.post(ruta, {'decision': 'rechazar', 'motivo': 'Ya pagado'}, format='json').status_code == 200
